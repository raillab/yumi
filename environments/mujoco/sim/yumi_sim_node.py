#!/usr/bin/env python3
"""YuMi MuJoCo simulation bridged into ROS 2.

Runs MuJoCo with the YuMi MJCF (and the floor / camera / lighting from
yumi_scene.xml), opens the interactive viewer, and exposes:

    Publishers
    ----------
    /joint_states         sensor_msgs/JointState      ~50 Hz, all hinge joints
    /camera/image_raw     sensor_msgs/Image           ~15 Hz, rgb8 from overhead cam
    /camera/camera_info   sensor_msgs/CameraInfo      paired with image_raw

    Subscribers
    -----------
    /yumi/joint_command   sensor_msgs/JointState      name -> position override

The command interface writes directly to MuJoCo's qpos (no actuators yet)
so MoveIt's joint_trajectory_controller can stream setpoints without
needing tuned PD gains. Once you wire up actuators in yumi_scene.xml,
swap the override for ctrl-target writes — the topic stays the same.

MuJoCo's viewer must own the OS event loop, so we run rclpy on a worker
thread and the sim/viewer on main.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

import mujoco
import mujoco.viewer
import numpy as np

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy

from sensor_msgs.msg import JointState, Image, CameraInfo
from std_msgs.msg import Header


SIM_ROOT = Path(os.environ.get("YUMI_SIM", "/opt/yumi_sim"))
SCENE_PATH = SIM_ROOT / "model" / "yumi_scene.xml"

JOINT_STATE_HZ = 50.0
IMAGE_HZ = 15.0
CAMERA_NAME = "overhead"
IMAGE_WIDTH = 640
IMAGE_HEIGHT = 480


class YumiSim(Node):
    def __init__(self, model: mujoco.MjModel, data: mujoco.MjData):
        super().__init__("yumi_mujoco_sim")
        self.model = model
        self.data = data
        self._lock = threading.Lock()

        self.hinge_joint_ids = self._collect_hinge_joints()
        self.joint_names = [
            mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, jid)
            for jid in self.hinge_joint_ids
        ]
        self.qpos_addrs = np.array(
            [model.jnt_qposadr[jid] for jid in self.hinge_joint_ids],
            dtype=np.int64,
        )
        self.get_logger().info(
            f"tracking {len(self.joint_names)} hinge joints: "
            f"{', '.join(self.joint_names) if self.joint_names else '<none>'}"
        )

        self.cam_id = mujoco.mj_name2id(
            model, mujoco.mjtObj.mjOBJ_CAMERA, CAMERA_NAME
        )
        if self.cam_id < 0:
            raise RuntimeError(
                f"camera '{CAMERA_NAME}' not found; check yumi_scene.xml"
            )
        self.renderer = mujoco.Renderer(model, IMAGE_HEIGHT, IMAGE_WIDTH)

        qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
        self.joint_pub = self.create_publisher(JointState, "/joint_states", qos)
        self.image_pub = self.create_publisher(Image, "/camera/image_raw", qos)
        self.info_pub = self.create_publisher(
            CameraInfo, "/camera/camera_info", qos
        )

        self.create_subscription(
            JointState, "/yumi/joint_command", self._on_joint_command, qos
        )

        self.create_timer(1.0 / JOINT_STATE_HZ, self._publish_joint_state)
        self.create_timer(1.0 / IMAGE_HZ, self._publish_camera)

        self._camera_info = self._build_camera_info()

    def _collect_hinge_joints(self) -> list[int]:
        """Return joint ids for every 1-DoF hinge joint in the model.

        URDF -> MJCF conversion turns every revolute URDF joint into a
        hinge. Free / ball joints (none in the stock YuMi description, but
        possible if a user adds a base) are skipped — they aren't valid
        targets for a JointState topic.
        """
        ids = []
        for jid in range(self.model.njnt):
            if self.model.jnt_type[jid] == mujoco.mjtJoint.mjJNT_HINGE:
                ids.append(jid)
        return ids

    def _build_camera_info(self) -> CameraInfo:
        """Pinhole intrinsics derived from MuJoCo's fovy + image size.

        MuJoCo doesn't expose K directly, so we recompute it from the
        vertical field of view declared in the MJCF. This matches what an
        offscreen renderer would actually produce.
        """
        fovy = self.model.cam_fovy[self.cam_id]
        f = 0.5 * IMAGE_HEIGHT / np.tan(0.5 * np.deg2rad(fovy))
        cx = IMAGE_WIDTH / 2.0
        cy = IMAGE_HEIGHT / 2.0
        info = CameraInfo()
        info.width = IMAGE_WIDTH
        info.height = IMAGE_HEIGHT
        info.distortion_model = "plumb_bob"
        info.d = [0.0] * 5
        info.k = [f, 0.0, cx, 0.0, f, cy, 0.0, 0.0, 1.0]
        info.r = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        info.p = [f, 0.0, cx, 0.0, 0.0, f, cy, 0.0, 0.0, 0.0, 1.0, 0.0]
        return info

    def _publish_joint_state(self) -> None:
        with self._lock:
            positions = self.data.qpos[self.qpos_addrs].tolist()
        msg = JointState()
        msg.header = Header()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = list(self.joint_names)
        msg.position = positions
        self.joint_pub.publish(msg)

    def _publish_camera(self) -> None:
        with self._lock:
            self.renderer.update_scene(self.data, camera=self.cam_id)
            rgb = self.renderer.render()
        stamp = self.get_clock().now().to_msg()

        img = Image()
        img.header.stamp = stamp
        img.header.frame_id = "overhead_camera"
        img.height = IMAGE_HEIGHT
        img.width = IMAGE_WIDTH
        img.encoding = "rgb8"
        img.is_bigendian = 0
        img.step = IMAGE_WIDTH * 3
        img.data = rgb.tobytes()
        self.image_pub.publish(img)

        info = self._camera_info
        info.header.stamp = stamp
        info.header.frame_id = "overhead_camera"
        self.info_pub.publish(info)

    def _on_joint_command(self, msg: JointState) -> None:
        if not msg.name or len(msg.position) != len(msg.name):
            self.get_logger().warn(
                "rejecting joint_command with empty name list or "
                "len(position) != len(name)"
            )
            return
        name_to_addr = {n: a for n, a in zip(self.joint_names, self.qpos_addrs)}
        unknown = []
        with self._lock:
            for name, value in zip(msg.name, msg.position):
                addr = name_to_addr.get(name)
                if addr is None:
                    unknown.append(name)
                    continue
                self.data.qpos[addr] = value
            mujoco.mj_forward(self.model, self.data)
        if unknown:
            self.get_logger().warn(
                f"ignored unknown joints in command: {unknown[:5]}"
                + (" ..." if len(unknown) > 5 else "")
            )


def _spin_thread(node: Node) -> None:
    try:
        rclpy.spin(node)
    except Exception as e:
        node.get_logger().error(f"rclpy spin crashed: {e}")


def main() -> int:
    if not SCENE_PATH.is_file():
        print(f"[yumi_sim] scene not found: {SCENE_PATH}", file=sys.stderr)
        return 2

    model = mujoco.MjModel.from_xml_path(str(SCENE_PATH))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    rclpy.init()
    node = YumiSim(model, data)
    spin = threading.Thread(target=_spin_thread, args=(node,), daemon=True)
    spin.start()

    # mj_step doesn't move qpos with no actuators, so the bot will just
    # sit at its rest pose until /yumi/joint_command writes new targets.
    # That's the point — the topic IS the control interface for now.
    print(f"[yumi_sim] launching viewer with {SCENE_PATH}")
    with mujoco.viewer.launch_passive(model, data) as viewer:
        target_dt = model.opt.timestep
        next_t = time.perf_counter()
        try:
            while viewer.is_running() and rclpy.ok():
                step_start = time.perf_counter()
                with node._lock:
                    mujoco.mj_step(model, data)
                viewer.sync()
                next_t += target_dt
                sleep_for = next_t - time.perf_counter()
                if sleep_for > 0:
                    time.sleep(sleep_for)
                else:
                    # Fell behind real time; resync to avoid spiral.
                    next_t = time.perf_counter()
        except KeyboardInterrupt:
            pass

    node.destroy_node()
    rclpy.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())

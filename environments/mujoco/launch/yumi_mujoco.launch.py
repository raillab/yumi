"""Bring up MuJoCo simulation + robot_state_publisher + RViz 2.

Run inside the container:
    ros2 launch /opt/yumi_sim/launch/yumi_mujoco.launch.py
or via the bashrc alias `yumi-launch`.

Three nodes start in parallel:
    - yumi_mujoco_sim : MuJoCo viewer + the ROS 2 bridge (this repo's
      sim/yumi_sim_node.py). Owns the GUI event loop, publishes
      /joint_states and /camera/image_raw.
    - robot_state_publisher : turns /joint_states into /tf so RViz can
      render the URDF in the same poses MuJoCo is rendering.
    - rviz2 : visual sanity check. Opens with a default config; users
      can save a customized one under /work/rviz/.

MoveIt 2 itself is not launched here — it needs a moveit_config package
specific to your gripper/EE setup. Once you generate one with the
MoveIt Setup Assistant, include its move_group launch from this file.
"""
import os
from pathlib import Path

from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node


YUMI_SIM = Path(os.environ.get("YUMI_SIM", "/opt/yumi_sim"))


def _load_urdf() -> str:
    urdf = YUMI_SIM / "model" / "yumi_prepared.urdf"
    return urdf.read_text() if urdf.is_file() else ""


def generate_launch_description() -> LaunchDescription:
    robot_description = _load_urdf()

    sim_node = ExecuteProcess(
        cmd=["python3", str(YUMI_SIM / "yumi_sim_node.py")],
        output="screen",
        name="yumi_mujoco_sim",
    )

    rsp = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="screen",
        parameters=[{"robot_description": robot_description}],
    )

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="log",
    )

    actions = [sim_node, rviz]
    if robot_description:
        actions.insert(1, rsp)
    return LaunchDescription(actions)

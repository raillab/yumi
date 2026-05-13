# YuMi MuJoCo Environment (Humble + MuJoCo 3)

A Docker image that boots a **MuJoCo 3** simulation of YuMi (ABB IRB 14000), bridged into **ROS 2 Humble** so MoveIt 2, RViz 2, and your perception stack drive the simulated robot the same way they drive the real one.

> **When to use this environment**
> Pick MuJoCo over Gazebo when you care about contact stability, simulation speed, or want a clear migration path to **MuJoCo MJX** (JAX-on-GPU, massively parallel rollouts for RL / sim2real). The trade-off vs. [`../ros2/`](../ros2/) is that controller plugins (`ros2_control` hardware interfaces, MoveIt servoing) aren't plug-and-play — the bridge here takes joint setpoints directly into MuJoCo's `qpos`.

---

## Contents
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [What's running inside](#whats-running-inside)
- [ROS 2 interface](#ros-2-interface)
- [Scene model](#scene-model)
- [WSL2 / WSLg notes](#wsl2--wslg-notes)
- [Extending toward MoveIt 2](#extending-toward-moveit-2)
- [Troubleshooting](#troubleshooting)

---

## Architecture

```
                +----------------------- container -----------------------+
                |                                                          |
   you / RViz   |   /joint_states   <--  yumi_mujoco_sim  -->  /camera/*  |
   MoveIt 2     |   /yumi/joint_command -->     |                          |
   perception   |                              MuJoCo 3                    |
                |                       (yumi_scene.xml -> yumi.mjcf)     |
                +----------------------------------------------------------+
                              ^                       ^
                              |                       |
                       URDF (Orebro)         camera intrinsics built
                       converted to MJCF     from MJCF fovy + image size
                       at docker build
```

The Dockerfile compiles the URDF to MJCF at build time using [`scripts/build_yumi_mjcf.py`](scripts/build_yumi_mjcf.py), so any model failure surfaces during `docker build`, not at first run.

---

## Prerequisites

- Docker 24+
- Linux host (native or WSL2 with WSLg)
- Optional: NVIDIA GPU with `nvidia-container-toolkit` (only needed if you plan to use MuJoCo MJX; the CPU path renders the YuMi scene fine)

No NVIDIA Omniverse, no proprietary licenses — MuJoCo has been Apache-2.0 since 2022.

---

## Quick start

```bash
cd environments/mujoco
./build_run.sh
```

The script:
1. Builds `yumi-mujoco:humble` (~3.5 GB; mostly ROS 2 desktop + MoveIt 2).
2. Runs the container with `--network host`, X11 + WSLg forwarding, and `./work` mounted at `/work`.

Inside the container, two aliases get you to a running sim:

```bash
yumi-sim       # MuJoCo viewer + ROS 2 bridge only
yumi-launch    # the above + robot_state_publisher + RViz 2
```

A MuJoCo window opens with the YuMi on a checker floor under an overhead camera. RViz 2 (if you used `yumi-launch`) needs a quick config: **Add → RobotModel** (description topic `/robot_description`) and **Add → Image** on `/camera/image_raw`.

Verify the bridge from a second shell:

```bash
docker exec -it yumi-mujoco bash
source /opt/ros/humble/setup.bash
ros2 topic list
ros2 topic hz /joint_states
ros2 topic hz /camera/image_raw
```

---

## What's running inside

| Component | Version | Notes |
|---|---|---|
| Base image | `osrf/ros:humble-desktop` | Same base as `../ros2/`, build cache shared |
| MuJoCo | 3.2.7 (overridable) | `pip install mujoco==${MUJOCO_VERSION}` |
| YuMi description | `OrebroUniversity/yumi@master` | Same source as `../ros2/` |
| MoveIt 2 / ros2_control | apt-pinned to Humble | For when you bolt a `moveit_config` on top |
| cv_bridge, image_transport | Humble apt | For `/camera/image_raw` consumers |

Pin a specific MuJoCo build for a reproducible image:

```bash
docker build \
    --build-arg MUJOCO_VERSION=3.2.7 \
    --build-arg YUMI_DESCRIPTION_REF=<sha> \
    -t yumi-mujoco:humble \
    environments/mujoco
```

---

## ROS 2 interface

| Topic | Type | Direction | Rate |
|---|---|---|---|
| `/joint_states` | `sensor_msgs/JointState` | sim → ROS | 50 Hz |
| `/yumi/joint_command` | `sensor_msgs/JointState` | ROS → sim | event-driven |
| `/camera/image_raw` | `sensor_msgs/Image` (rgb8) | sim → ROS | 15 Hz |
| `/camera/camera_info` | `sensor_msgs/CameraInfo` | sim → ROS | 15 Hz |

`/yumi/joint_command` reads `name` + `position` and writes those joints directly to MuJoCo's `qpos`. Send a quick test:

```bash
ros2 topic pub --once /yumi/joint_command sensor_msgs/JointState '{
  name: ["yumi_joint_1_l"],
  position: [0.5]
}'
```

The left shoulder should snap to 0.5 rad in the viewer.

> **Why `qpos` instead of `ctrl`?**
> The URDF-derived MJCF has no actuators — adding tuned PD gains for 14+ DoF is a project of its own. Direct `qpos` writes give MoveIt-style trajectory streaming a stable target without that bring-up. When you're ready to do dynamics-accurate control, add `<actuator>` blocks to `yumi_scene.xml` and swap the override in [`sim/yumi_sim_node.py`](sim/yumi_sim_node.py) for `data.ctrl[...] = target`.

---

## Scene model

The active scene is [`sim/yumi_scene.xml`](sim/yumi_scene.xml). It:
- includes the compiled `yumi.mjcf` (in `/opt/yumi_sim/model/` at runtime),
- adds a checker floor, sky, headlight, and a directional light,
- defines a fixed `overhead` camera at `(0.5, 0, 1.4)` looking down — this is what `/camera/image_raw` streams.

Edit the scene file, not the converted MJCF: `yumi.mjcf` is regenerated whenever the URDF or the build script changes.

To use a different YuMi description, override `YUMI_DESCRIPTION_REPO` / `YUMI_DESCRIPTION_REF` at build time. The conversion script looks for `yumi_grippers.urdf` first, then `yumi.urdf`, anywhere under the cloned tree.

---

## WSL2 / WSLg notes

`build_run.sh` auto-detects `/mnt/wslg` and mounts it through. On Windows 11 you get the MuJoCo viewer in a native window with no extra setup. Things to know:

- **DISPLAY** is forwarded from your WSL shell. If `echo $DISPLAY` is empty inside WSL, run `export DISPLAY=:0` and re-run the script.
- **Wayland vs X11**: WSLg runs both. MuJoCo's GLFW backend uses X11 by default — leave `MUJOCO_GL=glfw` (set in the Dockerfile).
- **NVIDIA GPU on WSL2**: install the Windows-side NVIDIA driver with the WSL CUDA option enabled. `nvidia-smi` should work inside WSL before the build script's GPU detection kicks in.
- **Performance**: MuJoCo's CPU path runs YuMi at faster-than-real-time on a modern laptop. The GPU flag only matters once you swap to MJX.

---

## Extending toward MoveIt 2

Two paths, depending on how mature your YuMi MoveIt config is:

1. **Use a community config.** Drop a `yumi_moveit_config` package under `./work/src/` and rebuild the workspace inside the container. Add its `move_group.launch.py` to [`launch/yumi_mujoco.launch.py`](launch/yumi_mujoco.launch.py). MoveIt will publish `/joint_trajectory_controller/joint_trajectory`; bridge that to `/yumi/joint_command` with a small relay node (10-line Python).

2. **Generate one with MoveIt Setup Assistant 2.** Run `ros2 run moveit_setup_assistant moveit_setup_assistant` inside the container, point it at `/opt/yumi_sim/model/yumi_prepared.urdf`, and save the generated package into `/work/src/yumi_moveit_config`. Same relay node applies.

A future iteration of this image will ship a `mujoco_ros2_control` hardware interface so MoveIt's `joint_trajectory_controller` drives MuJoCo natively, removing the relay. Issue welcome.

---

## Troubleshooting

**MuJoCo viewer opens but is black**
GL drivers aren't reaching the container. On a native Linux host install `mesa-utils` and run `glxinfo | grep OpenGL` from inside. On WSL2 confirm `/mnt/wslg` is mounted: `ls /mnt/wslg/.X11-unix`.

**`/joint_states` is empty (`name: []`)**
The URDF compiled without hinge joints — usually means the wrong URDF was picked up. Inspect the build log for the `[build_yumi_mjcf] tracking N hinge joints` line and check `/opt/yumi_sim/model/yumi_prepared.urdf`.

**`mujoco compile failed: mesh ... not found`**
A mesh path didn't get rewritten. Open `yumi_prepared.urdf` and verify every `<mesh filename="..."/>` resolves to an existing file on disk; if upstream changed the package layout, extend `PACKAGE_REGEX` in [`scripts/build_yumi_mjcf.py`](scripts/build_yumi_mjcf.py).

**`docker build` fails on `pip install mujoco`**
The official wheels need x86_64 Linux. ARM64 hosts (Apple Silicon under emulation, Raspberry Pi) need a source build — pin an older release or switch to MuJoCo's tarball install.

**RViz 2 shows the robot but at the wrong pose**
`robot_state_publisher` needs `/joint_states` from the bridge **and** the same URDF the bridge compiled. The launch file reads `yumi_prepared.urdf` directly to keep the two in sync.

---

## Image internals

- Base: `osrf/ros:humble-desktop`
- Sim root: `/opt/yumi_sim/` (env var `$YUMI_SIM`)
  - `model/yumi_prepared.urdf` — package paths rewritten to absolute
  - `model/yumi.mjcf` — MuJoCo-compiled URDF
  - `model/yumi_scene.xml` — scene wrapper (floor / lights / camera)
  - `model/meshes/` — symlink to the source meshes
  - `yumi_sim_node.py` — viewer + ROS 2 bridge
  - `launch/yumi_mujoco.launch.py` — bring-up
- ROS workspace placeholder: `/opt/yumi_ws/` (env var `$YUMI_WS`)
- User mount: `/work`

---

_Last touched: 2026-05. The MuJoCo Python API has been stable since 3.0; pin `MUJOCO_VERSION` if you depend on a specific renderer feature._

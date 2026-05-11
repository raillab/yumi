# YuMi ROS 1 Environment

A Docker image for controlling YuMi (ABB IRB 14000) through **ROS Kinetic** with MoveIt, ros_control, and the `kth-ros-pkg/yumi` package set.

> **When to use this environment**
> Pick ROS 1 if you want MoveIt-based motion planning, RViz visualization, Gazebo simulation, or to integrate YuMi alongside other ROS nodes (perception, force-torque sensors, etc.). For direct socket control via `yumipy`, use [`../python_sdk/`](../python_sdk/) instead.

---

## Why ROS Kinetic (and not Noetic / ROS 2)?

The canonical YuMi ROS package, [`kth-ros-pkg/yumi`](https://github.com/kth-ros-pkg/yumi), targets **Kinetic / Python 2** and was never ported to Noetic. Building it on Noetic requires a community fork plus Python-3 patches. This environment stays on Kinetic for compatibility. If you want ROS 2, see [`../ros2/`](../ros2/).

The image fixes the issues that made the original Kinetic build break in 2025:
- ROS apt GPG key rotation (now refreshed in the Dockerfile)
- Unpinned upstream branches (now pinned via `--build-arg`)
- Brittle line-number-based `sed` patch on `industrial_core` (now anchored to `cmake_minimum_required`)
- No X11 forwarding for RViz / Gazebo (now wired up in `build_run.sh`)
- No host workspace mount (now `./work → /work`)

---

## Prerequisites

- Docker 20.10+
- An X server on the host (Linux desktop, or XQuartz / VcXsrv if you need to forward across machines)
- Ethernet to YuMi's **XP23 service port** if you intend to drive the real robot

---

## Quick start

```bash
cd environments/ros
./build_run.sh
```

This builds the image as `yumi-ros:kinetic` and starts an interactive container with:
- `--network host` for direct controller access
- `DISPLAY` / `/tmp/.X11-unix` mounted for RViz / Gazebo
- `./work` (created automatically) mounted at `/work`

Inside the container:

```bash
# Verify X11 forwarding
xeyes &

# Sanity-check the workspace
echo $YUMI_WS                # /opt/yumi_depends_ws
ls $YUMI_WS/src              # cloned packages
```

## Launching MoveIt + RViz

The `kth-ros-pkg/yumi` package ships several launch files. The most common entry points:

```bash
# Simulation only — Gazebo + MoveIt + RViz
roslaunch yumi_launch yumi_gazebo_traj_pos_control.launch

# Real robot — assumes RAPID SERVER_LEFT/RIGHT modules are running on YuMi
roslaunch yumi_launch yumi_traj_pos_control.launch \
    robot_ip:=192.168.125.1
```

Adjust `robot_ip` to match the controller's XP23 IP. Verify reachability first:

```bash
ping -c 2 192.168.125.1
```

---

## Building YuMi-specific packages

The Dockerfile clones and builds these on first build:

| Package | Repo | Branch arg |
|---|---|---|
| `industrial_core` | `ros-industrial/industrial_core` | `INDUSTRIAL_CORE_REF` |
| `abb` | `ros-industrial/abb` | `ABB_REF` |
| `yumi` | `kth-ros-pkg/yumi` | `YUMI_REF` |
| `hector_models` | `tu-darmstadt-ros-pkg/hector_models` | `HECTOR_MODELS_REF` |
| `optoforce` | `kth-ros-pkg/optoforce` | `OPTOFORCE_REF` |
| `optoforce_ros` | `kth-ros-pkg/optoforce_ros` | `OPTOFORCE_ROS_REF` |
| `etherdaq_ros` | `kth-ros-pkg/etherdaq_ros` | `ETHERDAQ_REF` |
| `force_torque_tools` | `kth-ros-pkg/force_torque_tools` | `FT_TOOLS_REF` |

Override any of them at build time for a reproducible image:

```bash
docker build \
    --build-arg YUMI_REF=<commit-sha> \
    --build-arg ABB_REF=<commit-sha> \
    -t yumi-ros:kinetic \
    .
```

---

## Refreshing the `yumi` package later

If you need to pull updates without rebuilding the whole image:

```bash
# inside the container
cd $YUMI_WS
rm -rf build/ devel/
cd src && rm -rf yumi
git clone https://github.com/kth-ros-pkg/yumi.git
cd $YUMI_WS && catkin_make -DCMAKE_BUILD_TYPE=Release
```

> ⚠️ Deletes any local edits to the yumi package. Commit your changes first.

---

## Troubleshooting

**`apt-get update` fails with `NO_PUBKEY`**
The ROS Kinetic apt key was rotated in 2025. The Dockerfile already fetches the new one — if you've layered your own steps on top and broken this, re-add:
```dockerfile
RUN curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key | apt-key add -
```

**RViz / Gazebo opens with a black window or doesn't open at all**
- On the host: `xhost +local:root` (run once per X session).
- Confirm `DISPLAY` is set inside the container (`echo $DISPLAY`).
- For NVIDIA GPUs, install `nvidia-container-toolkit` and add `--gpus all` to the docker run command in `build_run.sh`.

**MoveIt cannot connect to the robot**
- Ensure the RAPID `SERVER_LEFT.mod` and `SERVER_RIGHT.mod` modules are loaded and running on the controller (see top-level [README](../../README.md#install-rapid-server-files-on-the-controller)).
- Both arms' tasks must show **Started** on the teach pendant.

**`industrial_trajectory_filters` build fails with C++11 errors**
The Dockerfile patches in `add_compile_options(-std=c++11)` after `cmake_minimum_required`. If you replaced that file by hand, either re-apply the patch or use a newer fork of `industrial_core`.

---

## Image internals

- Base: `osrf/ros:kinetic-desktop-full`
- Workspace root: `/opt/yumi_depends_ws` (env var `$YUMI_WS`)
- ROS + workspace are auto-sourced from `~/.bashrc`
- User code mount: `/work`

---

_Last verified: 2025-11 against `kth-ros-pkg/yumi@master`. Update the build args in [`Dockerfile`](Dockerfile) when pinning a new commit._

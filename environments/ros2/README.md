# YuMi ROS 2 Environment (Humble)

A Docker image with **ROS 2 Humble**, **MoveIt 2**, **ros2_control**, and the community ABB ROS 2 packages, scaffolded for YuMi (ABB IRB 14000) development.

> **When to use this environment**
> Pick ROS 2 if you're starting a new project that should be on a supported ROS distro long-term, want async/lifecycle nodes, or need DDS-based networking. The trade-off vs. [`../ros/`](../ros/) is that **YuMi-specific ROS 2 packages are community-maintained and incomplete** — expect to patch URDFs, port driver bindings, or write controller bridges yourself.

---

## State of YuMi on ROS 2 (as of 2026-05)

| Component | ROS 1 (Kinetic) | ROS 2 (Humble) |
|---|---|---|
| URDF / SRDF | `kth-ros-pkg/yumi` (frozen) | community forks (e.g. `OrebroUniversity/yumi`) |
| MoveIt config | `yumi_moveit_config` | needs porting / regeneration via MoveIt Setup Assistant 2 |
| Controller driver | `abb_driver` (RWS / EGM) | `ros-industrial/abb_ros2` (alpha) |
| RAPID server modules | `galou/yumipy` SERVER_LEFT/RIGHT | reused as-is — RAPID interface is unchanged |

The Dockerfile clones the community packages best-effort. If any upstream is unavailable, the build emits a warning and continues so you can drop your own packages into `src/`.

---

## Prerequisites

- Docker 20.10+
- Linux host with an X server (RViz 2 / Gazebo forwarding)
- Optional: `nvidia-container-toolkit` if you want GPU-accelerated rendering

---

## Quick start

```bash
cd environments/ros2
./build_run.sh
```

This builds `yumi-ros2:humble` and starts an interactive container with:
- `--network host` for DDS multicast and direct controller access
- X11 forwarding for RViz 2 / Gazebo
- `./work` mounted at `/work`

Inside the container:

```bash
# Sanity-check
ros2 topic list
echo $YUMI_WS                    # /opt/yumi_ws
ls $YUMI_WS/src                  # cloned packages

# X11 forwarding
xeyes &

# Display the YuMi URDF in RViz 2. The launch file lives in the local
# yumi_bringup package — the upstream OrebroUniversity/yumi_description
# package ships only ROS 1 launch files, so we provide a ROS-2 equivalent.
ros2 launch yumi_bringup display.launch.py

# Override the URDF path if your fork uses a xacro or a different filename:
ros2 launch yumi_bringup display.launch.py urdf_file:=urdf/yumi.urdf.xacro
```

---

## Bundled packages

Cloned from upstream at image-build time:

| Package | Repo | Build arg |
|---|---|---|
| `abb_ros2` | `ros-industrial/abb_ros2` | `ABB_ROS2_REF` |
| `abb_robot_driver_interfaces` | `ros-industrial/abb_robot_driver_interfaces` | `ABB_DRIVER_REF` |
| `yumi_description` | `OrebroUniversity/yumi` | `YUMI_DESCRIPTION_REF` |

Shipped in-repo under [`overlay/src/`](overlay/src/) and layered on top of the upstream clones:

| Package | What it provides |
|---|---|
| `yumi_bringup` | `display.launch.py` for RViz 2 (the upstream `yumi_description` ships only ROS 1 launch files). |

Override the upstream pins at build time for reproducibility:

```bash
docker build \
    --build-arg ABB_ROS2_REF=<sha> \
    --build-arg YUMI_DESCRIPTION_REF=<sha> \
    -t yumi-ros2:humble \
    .
```

---

## Adding your own packages

The container is workspace-friendly. Put sources in `./work/src/` on the host, then inside the container:

```bash
cd /opt/yumi_ws
ln -sf /work/src/<your_pkg> src/<your_pkg>     # or copy
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

Or work entirely under `/work`:

```bash
cd /work
mkdir -p src
# clone or copy packages into src/
colcon build --symlink-install
source install/setup.bash
```

---

## Talking to the real YuMi from ROS 2

The RAPID `SERVER_LEFT.mod` / `SERVER_RIGHT.mod` modules from `galou/yumipy` still apply — the controller-side interface is independent of the host ROS distro. To bridge from ROS 2:

1. Confirm the modules are loaded and started (see top-level [README](../../README.md#install-rapid-server-files-on-the-controller)).
2. Configure `abb_ros2` with the controller's XP23 IP (typically `192.168.125.1`).
3. Bring up the driver:
   ```bash
   ros2 launch abb_bringup abb_control.launch.py robot_ip:=192.168.125.1
   ```
   *(Exact launch file name depends on the abb_ros2 commit you build against.)*

If `abb_ros2` doesn't yet expose YuMi-shaped controllers, a common pattern is to keep motion control in the [`../python_sdk/`](../python_sdk/) container (yumipy, Python 2) and use this ROS 2 image for perception, planning, and visualization, exchanging poses over a small ZeroMQ / TCP bridge.

---

## Troubleshooting

**`ros2 topic list` shows nothing across containers**
DDS discovery requires multicast. `--network host` (already set in `build_run.sh`) usually suffices; otherwise set `ROS_LOCALHOST_ONLY=1` for a single-host setup or configure `FastDDS` peers explicitly.

**RViz 2 black window or "could not find display"**
Run `xhost +local:root` on the host once per X session. For NVIDIA GPUs, install `nvidia-container-toolkit` and add `--gpus all` to the `docker run` line in `build_run.sh`.

**`colcon build` fails on first build**
The Dockerfile builds best-effort and warns instead of failing the whole image. When the build doesn't produce an `install/setup.bash`, your shell startup prints `[warn] /opt/yumi_ws/install/setup.bash missing — overlay not built.`; if you skip past that warning you'll see `ros2 launch` errors like `Package 'yumi_bringup' not found: searching ['/opt/ros/humble']`. Inspect failures inside the container:
```bash
cd $YUMI_WS
colcon build --symlink-install --event-handlers console_direct+
```
Most failures here will be missing rosdep keys or community packages drifting against Humble — patch and rebuild.

**`abb_ros2` package missing or broken**
The ROS-Industrial ABB ROS 2 driver is under active development and has had API churn. Pin a known-good commit via `--build-arg ABB_ROS2_REF=<sha>`.

---

## Image internals

- Base: `osrf/ros:humble-desktop`
- Workspace root: `/opt/yumi_ws` (env var `$YUMI_WS`)
- ROS + workspace are auto-sourced from `~/.bashrc`
- User code mount: `/work`

---

_Last verified: 2026-05 against `abb_ros2@main`. Update build args when pinning a specific commit._

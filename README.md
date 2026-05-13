# YuMi (ABB IRB 14000) Development Environments

Docker-based dev environments for the WitsRobots YuMi (ABB IRB 14000), shipped in four flavors so you can pick the right tool for the job.

| Environment | Path | Use it for |
|---|---|---|
| **Python SDK** (Py2 + `yumipy`) | [`environments/python_sdk/`](environments/python_sdk/) | Direct socket control, scripted demos, vision-to-motion bridges. No ROS overhead. |
| **ROS 1** (Kinetic + MoveIt) | [`environments/ros/`](environments/ros/) | MoveIt motion planning, RViz, Gazebo simulation, integration with the `kth-ros-pkg/yumi` ecosystem. |
| **ROS 2** (Humble + MoveIt 2) | [`environments/ros2/`](environments/ros2/) | New projects on a supported distro. ROS 2 YuMi packages are community-maintained — expect to patch URDFs / port driver bindings. |
| **MuJoCo 3** (Humble + MuJoCo) | [`environments/mujoco/`](environments/mujoco/) | SOTA offline simulation — MuJoCo 3 driving the YuMi URDF, bridged to ROS 2 with an overhead camera. Migration path to MuJoCo MJX for RL. |

This top-level README focuses on the **Python SDK** path (the most direct way to drive YuMi). For ROS workflows, see the per-environment READMEs linked above.

The Python SDK uses `yumipy` from **`galou/yumipy@robotware6_06`** instead of the original `BerkeleyAutomation/yumipy`, which has outdated conventions and stale RAPID server files.

For the full calibration procedure (when, why, and how to update revolution counters) see [`getting_started/calibration.md`](getting_started/calibration.md). The reference document `documentation/Programming_YuMi_Robot.pdf` covers the controller-side RAPID setup in detail.

---

## Contents
- [What you get](#what-you-get)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [Networking to YuMi (XP23 Service Port)](#networking-to-yumi-xp23-service-port)
- [Install RAPID server files on the controller](#install-rapid-server-files-on-the-controller)
- [Calibrate / update revolution counters](#calibrate--update-revolution-counters)
- [Manual vs Auto mode](#manual-vs-auto-mode)
- [Move YuMi with Python (examples)](#move-yumi-with-python-examples)
- [Vision and motion split](#vision-and-motion-split)
- [Troubleshooting and tips](#troubleshooting-and-tips)
- [Version pins](#version-pins)
- [Optional: docker-compose](#optional-docker-compose)
- [Safety reminders](#safety-reminders)

---

## What you get

A Docker image that provides:
- **Python 2.7.18** from the official `python:2.7-slim-buster` base image (frozen on Docker Hub, no Anaconda dependency)
- `yumipy` from **`https://github.com/galou/yumipy` (branch `robotware6_06`)** installed from source, with build args to lock a commit SHA
- Classic scientific stack pinned for Py2 compatibility: `numpy 1.16`, `scipy 1.2`, `pyyaml 5.4`, `pyusb 1.0.2`, `cython 0.29`, `opencv-python 4.2.0.32` (last release with manylinux1 cp27 wheels)
- Quality-of-life tools: `ipython 5.x`, `tmux`, `nano`, `git`, `curl`, `iputils-ping`, `net-tools`

> **Note**: This container is intended to run **on the same machine physically connected via Ethernet** to YuMi's **XP23 Service Port**.

---

## Prerequisites
- Docker (tested with 24+)
- An Ethernet port and cable to connect to YuMi's **XP23 Service Port**
- Access to the YuMi teach pendant and controller to load RAPID modules

No ROS is required for this workflow. If you want ROS, see [`environments/ros/`](environments/ros/) (ROS 1) or [`environments/ros2/`](environments/ros2/) (ROS 2).

---

## Quick start

1) **Clone this project**.

2) **Build and run** the container in one go using the helper script:
```bash
cd environments/python_sdk
./build_run.sh
```
This builds `yumi-dev:py2`, mounts `environments/python_sdk/work/` from the host as `/work` inside the container (so any script edited on the host shows up live in the container and vice versa), and drops you into an interactive shell with `--network host` for direct controller access. `docker compose up --build` from the same directory does the same thing if you prefer compose.

Manual `docker build` / `docker run` still works if you want to mount a different host directory — see `build_run.sh` for the exact invocation.

3) **Verify Python 2 and yumipy** inside the container (these run automatically on `CMD`, but you can re-check anytime):
```bash
python -V          # Python 2.7.18
python -c "import yumipy; print('yumipy OK')"
```

4) **Test reachability to the controller** (example IPs shown below — adjust to your setup):
```bash
# Example: controller at 192.168.125.1 (XP23), host set to 192.168.125.82/24
ping -c 2 192.168.125.1
```

5) **Run a sample motion script** (see [Move YuMi with Python (examples)](#move-yumi-with-python-examples)). Drop your `.py` files into `environments/python_sdk/work/` on the host — they appear as `/work/*.py` inside the container, and any edit you make in either place is immediately visible to the other.

---

## Networking to YuMi (XP23 Service Port)
YuMi's service port typically exposes a controller IP (commonly **192.168.125.1**) with your PC configured on the same subnet (e.g., **192.168.125.82/24**). You *usually do not need to change the robot IP*.

- **Host network mode** is recommended when running Docker so Python can directly open sockets to YuMi:
  ```bash
  docker run -it --rm --network host -v $(pwd):/work yumi-dev:py2 bash
  ```
- Alternatively, configure your container with a static IP on the same subnet and verify routing.

> If you can't reach the controller (no ping / socket error), double-check your host NIC IP, firewall, and that you're connected to **XP23**.

---

## Install RAPID server files on the controller

`yumipy` does not speak any first-party ABB protocol. It connects to two custom RAPID modules — `SERVER_LEFT.mod` and `SERVER_RIGHT.mod` — that must be loaded into the controller's `T_ROB_L` and `T_ROB_R` tasks and *running*. The server tasks listen on TCP **5000** (left) and **5001** (right).

```
host PC ───── XP23 Ethernet ─────▶ YuMi controller @ 192.168.125.1
  │                                  ├─ T_ROB_L → SERVER_LEFT.mod  → tcp/5000
  └─ yumipy ────────────────────────▶└─ T_ROB_R → SERVER_RIGHT.mod → tcp/5001
```

The container ships the `.mod` files at `/opt/yumipy/RAPID/` and provides a CLI helper, `install_yumi_servers`, that automates everything that *can* be automated. Hardware safety interlocks (Auto-mode key, Motors On, the enabling device, and Play) intentionally still require a human at the pendant.

### Option A — Automated (recommended)

From inside the running container:

```bash
# Upload the .mod files to the controller via FTP (anonymous on XP23).
install_yumi_servers --probe

# Or — also load them into the running RAPID tasks and PP-to-main via Robot Web Services.
install_yumi_servers --rws --rws-user "Default User" --rws-pw robotics --probe
```

Useful flags:

| Flag | Default | Notes |
|---|---|---|
| `--ip` | `192.168.125.1` | Controller IP if not the XP23 default |
| `--src-dir` | `/opt/yumipy/RAPID` | Where to find `SERVER_LEFT.mod` / `SERVER_RIGHT.mod` |
| `--user` / `--pw` | `Default User` / `robotics` | FTP credentials. IRC5 factory account; anonymous FTP on YuMi is read-only and will fail with `550 Permission denied`. |
| `--rws` | off | Also load modules and PP-to-main via Robot Web Services |
| `--rws-user` / `--rws-pw` | `Default User` / `robotics` | RWS credentials (factory defaults; change for production) |
| `--probe` | off | TCP-probe ports 5000/5001 after the upload to confirm the servers are listening |

After `install_yumi_servers` finishes, the script prints the exact pendant steps that still need a human. On a typical first-time install:

1. Activate both `T_ROB_L` and `T_ROB_R` tasks (Quickset → Tasks).
2. **Motors On** (white button on the pendant body).
3. **Manual**: hold the enabling device. **Auto**: confirm permission to start.
4. Press **Play (▶)**.
5. Verify: `nc -zv 192.168.125.1 5000 5001` — both should report "succeeded".

After that one-time pendant setup, repeat invocations of `install_yumi_servers --rws` push module updates and reload the running tasks **without** any pendant work — the robot picks up the new code on the next iteration of its `SocketAccept` loop. You only need to walk back to the pendant after a fault, an E-stop, or if Auto mode was disabled.

The script source is at [`environments/python_sdk/scripts/install_yumi_servers.py`](environments/python_sdk/scripts/install_yumi_servers.py); the underlying RWS calls (mastership request, `loadmod`, `pcp`, mastership release) are documented inline.

### Option B — Manual (USB stick + pendant)

If you prefer not to use FTP/RWS, or you're doing the very first install and want to verify each step by hand:

1. From the container, copy the modules to your host's mounted workspace:
   ```bash
   cp /opt/yumipy/RAPID/SERVER_LEFT.mod /opt/yumipy/RAPID/SERVER_RIGHT.mod /work/
   ```
2. Move the files onto a USB stick.
3. On the pendant: **ABB menu → Program Editor**, switch to the `T_ROB_L` task at the top, then **Modules → File → Load Module…**, browse to USB, select `SERVER_LEFT.mod`, **Load**.
4. Repeat for `T_ROB_R` with `SERVER_RIGHT.mod`.
5. If the controller errors with **"duplicate symbol for main()"**: there is already a `main()` in that task (typically ABB's default `Module1`). Either rename the existing `PROC main()` to `PROC main_old()`, or set a different entry point under the **Tasks** page.
6. **PP to Main** on each task (Debug → PP to Main, switch tasks, repeat).
7. Motors On → enabling device / Auto → **Play**.

Reference: `documentation/Programming_YuMi_Robot.pdf` (~pp. 16–18).

### Verifying the connection

If `import yumipy` succeeds but `YuMiRobot()` raises `YuMiCommException: Request timed out` or you see `Connection refused` on a TCP probe, work through this checklist in order. The triage script is reproduced in [`getting_started/`](getting_started/) for convenience.

```bash
IP=192.168.125.1
ping -c 2 -W 2 "$IP"        # ICMP — basic reachability
nc -zv -w 3 "$IP" 5000      # left server port
nc -zv -w 3 "$IP" 5001      # right server port
```

Outcome → likely cause:

- **`ping` fails** → either the container isn't on the host network (re-run with `--network host`) or the host NIC isn't on `192.168.125.0/24`. Set the host NIC manually: `sudo ip addr add 192.168.125.50/24 dev <iface>`.
- **`ping` works, `nc` says "Connection refused"** → controller TCP stack is alive but the RAPID server module is not running. Re-run `install_yumi_servers` and check the pendant: tasks activated, PP at main, motors on, dead-man held (Manual) or Auto + Play.
- **`ping` works, `nc` says "Connection timed out"** → routing problem somewhere between host and controller (firewall, wrong subnet, container on bridge net).
- **`nc` succeeds for both** → networking is fine; if Python still times out, it's controller-side state (motors off, fault, dead-man released). Reset, motors on, Play.

### Network tools inside the container

The image ships with `ping`, `ip`, `ss`, `nc`, `tcpdump`, and `traceroute` for diagnostics. If you need anything beyond that, install ad-hoc with `apt-get update && apt-get install -y --no-install-recommends <pkg>`.

---

## Calibrate / update revolution counters

Full procedure with safety checklist, pose alignment, and post-calibration verification: [`getting_started/calibration.md`](getting_started/calibration.md).

Quick reference (when arms are already aligned to their mechanical markers):

1. Put the robot in its **calibrated pose** by aligning the axis markers. Reference joint angles (deg):
   - **Left**: `[0, -130, 30, 0, 40, 0, 135]`
   - **Right**: `[0, -130, 30, 0, 40, 0, -135]`
2. On the pendant, open the **Calibration** page (top-left menu).
3. Select the arm to calibrate.
4. Press **Play**, then **OK** through the prompts.

Repeat for the other arm as needed.

---

## Manual vs Auto mode
- **Auto mode** runs ~10x faster than Manual. To enter Auto:
  1. Tap the bottom-right button on the pendant.
  2. Choose the **first icon** (Auto).
  3. Ensure the robot is calibrated and your RAPID program entry is set to `main`.
  4. If a program crashes, switch back to **Manual**, **Reset**, then re-enter **Auto**.

---

## Move YuMi with Python (examples)

Working examples that match the actual `yumipy` API live in [`getting_started/`](getting_started/) and run unmodified inside the container.

### 1) Basic connection and joint move
File: [`getting_started/demo_move_joints.py`](getting_started/demo_move_joints.py)

```python
from __future__ import print_function
import time
from yumipy import YuMiRobot, YuMiState

if __name__ == "__main__":
    yumi = YuMiRobot()
    try:
        q_left = YuMiState([0, -130, 30, 0, 40, 0, 135])
        yumi.left.goto_state(q_left)

        q_right = YuMiState([0, -130, 30, 0, 40, 0, -135])
        yumi.right.goto_state(q_right)

        time.sleep(1)
        print("Done.")
    finally:
        yumi.stop()
```

Run:
```bash
python /work/getting_started/demo_move_joints.py
```

### 2) Simple Cartesian move
File: [`getting_started/demo_move_cartesian.py`](getting_started/demo_move_cartesian.py)

```python
from __future__ import print_function
from yumipy import YuMiRobot

if __name__ == "__main__":
    yumi = YuMiRobot()
    try:
        # +1 cm along the tool's X axis on the left arm
        yumi.left.goto_pose_delta((0.01, 0.0, 0.0))
        print("Moved 1 cm in X")
    finally:
        yumi.stop()
```

> **Safety**: Always validate poses and trajectories in free space at low speed before approaching fixtures or tools. Use Manual mode for first runs.

### Class names — quick reference

The package is `yumipy`, the robot class is `YuMiRobot`, and joint configurations wrap as `YuMiState([j1, ..., j7])`. There is no `yumi` (lowercase) module or `YumiRobot` class — those are common typos that will produce `ImportError`.

---

## Vision and motion split
Due to software compatibility, **keep vision and motion as separate programs**:
- **Vision app**: capture image(s), split into tiles (e.g., 8x8 for chess), classify with your model, decide the best move. This app can be Python 3 and run **outside** this container if desired.
- **Motion app**: parse the chosen move and command YuMi via `yumipy` (Python 2 in this container).

A simple bridge can be a file/socket/HTTP message passing the parsed move to the motion script.

---

## Troubleshooting and tips

- **"duplicate symbol for main()"** when loading RAPID: rename your `main` entry and update the Tasks page accordingly.
- **Cannot connect from Python**: confirm RAPID servers running (both arms), check network (host IP/subnet), and that Docker uses `--network host`.
- **`ImportError: No module named yumipy`**: the image's `CMD` runs an import smoke test on container start — if it fails, the build did not complete the `yumipy` install. Rebuild without cache: `docker build --no-cache -t yumi-dev:py2 .`
- **`pip install` fails with `No matching distribution`**: PyPI no longer serves Py2 wheels for many packages. The pinned versions in the Dockerfile have working cp27 wheels — if you add packages, look for releases circa **2015-2017** on the PyPI release history page.
- **Emergency stops / faults**: switch to Manual, reset faults, verify rev counters, then return to Auto.

---

## Version pins
These versions work under Python 2.7 with the RobotWare 6.06 servers:

| Package | Version | Notes |
|---|---|---|
| Python | 2.7.18 | from `python:2.7-slim-buster` (final Py2 release) |
| pip | <21 | newer pip drops Py2 |
| setuptools | <45 | newer setuptools drops Py2 |
| numpy | 1.16.6 | last Py2-compatible release |
| scipy | 1.2.3 | last Py2-compatible release |
| cython | 0.29.36 | |
| pyyaml | 5.4.1 | |
| pyusb | 1.0.2 | |
| opencv-python | 4.2.0.32 | last with manylinux1 cp27 wheels |
| ipython | 5.10.0 | last 5.x supports Py2 |

> If a newer package forces Python 3, pick an older release circa **2015-2017** on its PyPI page. Check the release's "Built Distributions" section for a `cp27` wheel before pinning.

---

## Optional: docker-compose
A ready-made compose file is included at [`environments/python_sdk/docker-compose.yml`](environments/python_sdk/docker-compose.yml):
```bash
cd environments/python_sdk
docker compose up --build
```

---

## Dockerfile

The active Dockerfile lives at [`environments/python_sdk/Dockerfile`](environments/python_sdk/Dockerfile). It is the source of truth — do not copy-paste a snapshot of it into this README, since the two will drift.

To pin a reproducible image to a specific `yumipy` commit:
```bash
docker build \
    --build-arg YUMIPY_REF=<commit-sha> \
    -t yumi-dev:py2 \
    environments/python_sdk
```

---

## Safety reminders
- Validate trajectories at low speed in Manual before Auto.
- Keep clear of pinch points and respect YuMi's work envelope.
- Confirm tool and payload data in the controller before Cartesian moves.
- Always have the emergency stop within reach during first runs.

---

## License and credits
- `yumipy` — original authors (BerkeleyAutomation), with fixes by `galou/yumipy` contributors.
- This environment bundles only open-source tools. ABB and YuMi are trademarks of ABB.

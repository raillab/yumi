# YuMi - General Lab Code
# YuMI (ABB IRB 14000) Development Environment

A **Docker‑based Python 2** environment to control a YuMI robot with `yumipy` (RobotWare 6.06–compatible fork). No ROS required.

The original `BerkeleyAutomation/yumipy` has outdated conventions. We use **`galou/yumipy@robotware6_06`**, which fixes several issues and updates the RAPID server files.

---

## Contents
- [What you get](#what-you-get)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [Networking to YuMI (XP23 Service Port)](#networking-to-yumi-xp23-service-port)
- [Install RAPID server files on the controller](#install-rapid-server-files-on-the-controller)
- [Calibrate / update revolution counters](#calibrate--update-revolution-counters)
- [Manual vs Auto mode](#manual-vs-auto-mode)
- [Move YuMI with Python (examples)](#move-yumi-with-python-examples)
- [Vision & motion split](#vision--motion-split)
- [Troubleshooting & tips](#troubleshooting--tips)
- [Version pins](#version-pins)
- [Optional: docker‑compose](#optional-docker-compose)

---

## What you get

A Docker image that provides:
- **Python 2.7** userspace with a curated set of **2015–2019 era** packages to avoid Python 3 conflicts
- `yumipy` from **`https://github.com/galou/yumipy` (branch `robotware6_06`)** installed from source
- Classic scientific stack pinned for Py2 compatibility: `numpy 1.16`, `scipy 1.2`, `pyyaml 5.4`, `pyusb 1.0.2`, `cython 0.29`, optional `opencv-python 4.2.0.32`
- Quality‑of‑life tools: `ipython 5.x`, `tmux`, `nano`, `git`, `curl`

> **Note**: This container is intended to run **on the same machine physically connected via Ethernet** to YuMI’s **XP23 Service Port**.

---

## Prerequisites
- Docker (tested with 24+)
- An Ethernet port and cable to connect to YuMI’s **XP23 Service Port**
- Access to the YuMI teach pendant & controller to load RAPID modules

No ROS is required for this workflow.

---

## Quick start

1) **Clone this project** (or copy the `Dockerfile` and this README into your workspace).

2) **Build the image**:
```bash
# From the folder containing the Dockerfile
docker build -t yumi-dev:py2 .
```

3) **Run the container** (recommended: host networking + mount your code):
```bash
# Replace /path/to/your/code with your local path containing your Python scripts
# If your host is directly cabled to YuMI’s service port, host networking is simplest

docker run -it --rm \
  --network host \
  -v /path/to/your/code:/work \
  --name yumi-dev \
  yumi-dev:py2 bash
```

4) **Verify Python 2 & yumipy** inside the container:
```bash
python -V          # Python 2.7.x
python -c "import yumi; print('yumipy OK')"
```

5) **Test reachability to the controller** (example IPs shown below—adjust to your setup):
```bash
# Example: controller at 192.168.125.1 (XP23), host set to 192.168.125.82/24
ping -c 2 192.168.125.1
```

6) **Run a sample motion script** (see [Move YuMI with Python (examples)](#move-yumi-with-python-examples)).

---

## Networking to YuMI (XP23 Service Port)
YuMI’s service port typically exposes a controller IP (commonly **192.168.125.1**) with your PC configured on the same subnet (e.g., **192.168.125.82/24**). You *usually do not need to change the robot IP*.

- **Host network mode** is recommended when running Docker so Python can directly open sockets to YuMI:
  ```bash
  docker run -it --rm --network host -v $(pwd):/work yumi-dev:py2 bash
  ```
- Alternatively, configure your container with a static IP on the same subnet and verify routing.

> If you can’t reach the controller (no ping / socket error), double‑check your host NIC IP, firewall, and that you’re connected to **XP23**.

---

## Install RAPID server files on the controller
You must load the **server modules** that `yumipy` communicates with:

- From **`galou/yumipy`** repo under `rapid/` copy **`SERVER_LEFT.mod`** and **`SERVER_RIGHT.mod`** to your PC.
- Load them onto YuMI’s controller following the ABB manual (see ~pp. 16–18 in *HandBook Guidance on the programming of ABB YuMi IRB 14000*). The ROS tutorial is also helpful: *abb_driver → InstallServer*.
- In the **Tasks** page, set the entry point (`main`) appropriately. If you encounter a *“duplicate symbol for main()”* error, rename the main procedure and set the new entry in Tasks.
- Ensure both arms’ server tasks are started.

Once installed and running, your Python client can connect using `yumipy`.

---

## Calibrate / update revolution counters
When axes have been moved/serviced or after fault states, you may need to update the rev counters:

1. Put the robot in its **calibrated pose** by aligning the axis markers. For convenience, target joint angles (deg):
   - **Left**: `[0, -130, 30, 0, 40, 0, 135]`
   - **Right**: `[0, -130, 30, 0, 40, 0, -135]`
2. On the pendant, open the **Calibration** page (top‑left menu).
3. Select the arm to calibrate.
4. Press **Play**, then **OK** through the prompts.

Repeat for the other arm as needed.

---

## Manual vs Auto mode
- **Auto mode** runs ~10× faster than Manual. To enter Auto:
  1. Tap the bottom‑right button on the pendant.
  2. Choose the **first icon** (Auto).
  3. Ensure the robot is calibrated and your RAPID program entry is set to `main`.
  4. If a program crashes, switch back to **Manual**, **Reset**, then re‑enter **Auto**.

---

## Move YuMI with Python (examples)
Below are minimal examples you can place in your mounted `/work` directory and run inside the container.

### 1) Basic connection and joint move
```python
# file: demo_move_joints.py
from __future__ import print_function
import time
from yumi import YumiRobot

# Connect to both arms (defaults assume servers are running)
with YumiRobot() as yumi:
    # Example: move left arm to a known joint configuration (degrees)
    # Adjust velocities/accels to your safety policy and workspace
    q_left = [0, -130, 30, 0, 40, 0, 135]
    yumi.left.goto_state(q_left, v=20, a=50)

    # Mirror pose on the right arm
    q_right = [0, -130, 30, 0, 40, 0, -135]
    yumi.right.goto_state(q_right, v=20, a=50)

    time.sleep(1)
    print("Done.")
```

Run:
```bash
python demo_move_joints.py
```

### 2) Simple Cartesian move (example)
```python
# file: demo_move_cartesian.py
from __future__ import print_function
from yumi import YumiRobot

with YumiRobot() as yumi:
    # Move left TCP by small delta in tool frame (example only)
    pose = yumi.left.get_pose()
    pose[0] += 0.01   # +1 cm in X
    yumi.left.goto_pose(pose, v=20, a=50)
    print("Moved 1 cm in X")
```

> **Safety**: Always validate poses and trajectories in free space at low speed before approaching fixtures or tools. Use Manual mode for first runs.

---

## Vision & motion split
Due to software compatibility, **keep vision and motion as separate programs**:
- **Vision app**: capture image(s), split into tiles (e.g., 8×8 for chess), classify with your model, decide the best move. This app can be Python 3 and run **outside** this container if desired.
- **Motion app**: parse the chosen move and command YuMI via `yumipy` (Python 2 in this container).

A simple bridge can be a file/socket/HTTP message passing the parsed move to the motion script.

---

## Troubleshooting & tips

- **“duplicate symbol for main()”** when loading RAPID: rename your `main` entry and update the Tasks page accordingly.
- **Cannot connect from Python**: confirm RAPID servers running (both arms), check network (host IP/subnet), and that Docker uses `--network host`.
- **Python package conflicts**: this image pins to Py2‑compatible versions. If you add extras, prefer **2015–2017** era versions from PyPI.
- **Emergency stops / faults**: switch to Manual, reset faults, verify rev counters, then return to Auto.

---

## Version pins
These versions work well under Python 2.7 and RobotWare 6.06 servers:

| Package | Version |
|---|---|
| Python | 2.7.x |
| numpy | 1.16.6 |
| scipy | 1.2.3 |
| cython | 0.29.36 |
| pyyaml | 5.4.1 |
| pyusb | 1.0.2 |
| opencv-python *(optional)* | 4.2.0.32 |
| ipython | 5.10.0 |

> If a newer package forces Python 3, pick an older release circa **2015–2017** on its PyPI page.

---

## Optional: docker‑compose
If you prefer `docker-compose`:
```yaml
version: "3.9"
services:
  yumi:
    image: yumi-dev:py2
    build: .
    network_mode: host
    volumes:
      - ./work:/work
    stdin_open: true
    tty: true
```

---

## Dockerfile

> Place this as `Dockerfile` next to this README and build with `docker build -t yumi-dev:py2 .`.

```dockerfile
# ----------------------------------------------------------------------------
# YuMI dev container (Python 2.7) with yumipy (galou/robotware6_06)
# No ROS required. Intended for direct Ethernet link to ABB YuMI XP23 port.
# ----------------------------------------------------------------------------

# Use an LTS base that can fetch build tools; we install Miniconda2 to get Py2.
FROM ubuntu:18.04

# Noninteractive APT
ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    PATH=/opt/conda/bin:$PATH

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    build-essential \
    git \
    curl \
    wget \
    libusb-1.0-0 \
    libusb-1.0-0-dev \
    libssl1.1 \
    libgl1 \
    libgtk2.0-0 \
    pkg-config \
    tmux \
    nano \
 && rm -rf /var/lib/apt/lists/*

# -----------------------------
# Install Miniconda2 (Python 2)
# -----------------------------
RUN wget -q https://repo.anaconda.com/miniconda/Miniconda2-latest-Linux-x86_64.sh -O /tmp/miniconda.sh \
 && bash /tmp/miniconda.sh -b -p /opt/conda \
 && rm -f /tmp/miniconda.sh \
 && conda config --set always_yes yes --set changeps1 no \
 && conda update -q conda

# Create a dedicated conda env (py27) and install pinned deps
RUN conda create -n py27 python=2.7 \
 && /opt/conda/envs/py27/bin/pip install \
      numpy==1.16.6 \
      scipy==1.2.3 \
      cython==0.29.36 \
      pyyaml==5.4.1 \
      pyusb==1.0.2 \
      ipython==5.10.0 \
      opencv-python==4.2.0.32 \
 && ln -s /opt/conda/envs/py27/bin/python /usr/local/bin/python \
 && ln -s /opt/conda/envs/py27/bin/pip /usr/local/bin/pip

# -----------------------------
# Install yumipy (galou fork)
# -----------------------------
WORKDIR /opt
RUN git clone -b robotware6_06 --single-branch https://github.com/galou/yumipy.git \
 && cd yumipy \
 && /opt/conda/envs/py27/bin/python setup.py install

# Workspace
RUN mkdir -p /work
WORKDIR /work

# Convenience: default to bash and show Python 2 on login
CMD ["bash", "-lc", "python -V && echo 'Ready. Your code is in /work' && bash"]
```

---

## Safety reminders
- Validate trajectories at low speed in Manual before Auto.
- Keep clear of pinch points and respect YuMI’s work envelope.
- Confirm tool & payload data in the controller before Cartesian moves.

---

## License & credits
- `yumipy` © original authors; fork © contributors at `galou/yumipy`.
- This environment bundles only open‑source tools. ABB® and YuMI® are trademarks of ABB.
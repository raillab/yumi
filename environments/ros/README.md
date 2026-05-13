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

## Install RAPID server files on the controller (kth driver)

The `kth-ros-pkg/yumi` driver does **not** use yumipy's `SERVER_LEFT.mod` / `SERVER_RIGHT.mod` modules — it ships its own RAPID code under `yumi_hw/rapid/`. The two stacks are mutually exclusive on the same controller; unload yumipy's modules before loading these (and vice versa to go back).

What the launches need:

| Component | RAPID source | Listens on |
|---|---|---|
| Arms (EGM via `yumi_hw_ifce_node`) | `yumi_hw/rapid/RWS/` | RWS tcp/80 (always-on) + EGM/UDP |
| Grippers (`yumi_gripper_node`) | `yumi_hw/rapid/Grippers/` | tcp/13000 (command) + tcp/13002 (state) |
| Legacy pure-TCP variant | `yumi_hw/rapid/ABB_driver/` | not used by `yumi_*_traj_*_control.launch` |

### Step 1 — FTP the files to the controller

From inside the container:

```bash
# Defaults: profiles=rws,grippers, IP=192.168.125.1, FTP=Default User/robotics.
install_yumi_kth_servers --probe

# Custom IP / explicit profiles:
install_yumi_kth_servers --ip 192.168.0.50 --profiles rws,grippers,abb_driver --probe
```

The script:
- Logs into IRC5 FTP (factory creds `Default User` / `robotics` — anonymous is read-only and will get `550 Permission denied`).
- Creates `HOME/yumi_kth/rws/`, `HOME/yumi_kth/grippers/`, and (if requested) `HOME/yumi_kth/abb/` on the controller.
- Uploads each profile into its own subdirectory because `RWS/` and `Grippers/` each ship distinct copies of `ROS_common.sys` / `ROS_messages.sys` (verified with `diff`); a flat upload would silently overwrite them.
- With `--probe`, TCP-checks the ports each profile will eventually listen on.

After upload but before the pendant work, the probe is expected to show:

```
[probe] 192.168.125.1:80    -> open                          # RWS, always running
[probe] 192.168.125.1:13000 -> [Errno 111] Connection refused # gripper command — not yet bound
[probe] 192.168.125.1:13002 -> [Errno 111] Connection refused # gripper state — not yet bound
```

### Step 2 — Wire the modules into RAPID tasks at the pendant

Hardware safety interlocks make this step non-automatable. On the pendant:

1. **Unload conflicting modules.** Open Program Editor → Modules. If `SERVER_LEFT` / `SERVER_RIGHT` (yumipy) are loaded in `T_ROB_L` / `T_ROB_R`, unload them first.
2. **Open the load dialog**: Program Editor → switch to the target task at the top → Modules → File → Load Module → browse to `HOME/yumi_kth/<profile>/`. The same dialog loads `.mod` and `.sys` files; `.sys` files aren't standalone runtime code, they're dependencies (shared constants, message structs, socket helpers, hand state machines) and must live in the **same task** as the `.mod` that imports them.
3. **Load this exact file → task mapping**. Every `.mod` below declares its own `PROC main()`, so each `.mod` must live in its own task — they cannot share. The `.sys` files attach to the task that holds the `.mod` which uses them.

   | File | Source | Target task |
   |---|---|---|
   | `ROS_motion_left.mod` | `rws/` | `T_ROB_L` |
   | `ROS_motion_right.mod` | `rws/` | `T_ROB_R` |
   | `ROS_stateServer.mod` | `rws/` | **dedicated SEMISTATIC task** — e.g. `T_BCK1` / `T_ROS_STATE`. **Not** `T_ROB_L/R` (they already hold a `main`). |
   | `ROS_common.sys`, `ROS_messages.sys`, `ROS_socket.sys` (RWS copies) | `rws/` | every task that loaded any RWS `.mod` above |
   | `GripperMotion_left.mod` + `HandDriver_left.sys` | `grippers/` | left-gripper task (e.g. `T_ROB_L_HAND`) |
   | `GripperMotion_right.mod` + `HandDriver_right.sys` | `grippers/` | right-gripper task (e.g. `T_ROB_R_HAND`) |
   | `Gripper_motionServer.mod` | `grippers/` | gripper background task — binds **tcp/13000** |
   | `Gripper_stateServer.mod` | `grippers/` | gripper background task — binds **tcp/13002** |
   | `ROS_common.sys`, `ROS_messages.sys`, `ROS_socket.sys` (Grippers copies) | `grippers/` | every task that loaded any gripper `.mod` above |

   > ⚠️ `rws/ROS_common.sys` and `grippers/ROS_common.sys` both declare `MODULE ROS_common` and **cannot coexist in the same RAPID task** — that is why the kth driver expects separate gripper tasks. If your controller's task list (Quickset → Tasks) has no `*_HAND` / gripper tasks, you will need to add them in System Parameters or merge the two `ROS_common.sys` files by hand.

   **If a target task doesn't exist** (e.g. no SEMISTATIC task for `ROS_stateServer`, no `*_HAND` tasks), add it via System Parameters → Configuration → Controller → Task → Add. For the state server a minimal config is:

   ```
   Name        = T_ROS_STATE
   Type        = SEMISTATIC
   TrustLevel  = NoSafety
   Main entry  = main
   Use Mechanical Unit Group = <blank>   ; state server only reads joint values
   ```

   After saving the System Parameters entry, **I-start** the controller (Restart → Advanced → **Reset System**, *not* the default "Restart" or "Reset RAPID" — those keep the old task topology and the new task won't appear). The I-start re-reads `SYS.cfg` and applies the new task; modules previously loaded via "Load Module" into other tasks may need to be re-loaded afterward (the `.mod` / `.sys` files themselves stay on disk in `HOME/yumi_kth/`).

   > After the I-start IRC5 will print *"default mechanical unit group used and task performs no movement by mechanical unit but can read motion data"* — this is informational, not an error. The state server only needs to read joint values (`CJointT`), which is exactly what that capability allows. Leaving the MUG blank is correct.
   >
   > If the task still doesn't appear after I-start, you've hit the multitasking license cap (YuMi RW6 typically allows ~6 NORMAL/SEMISTATIC tasks total). Drop an unused stock task (e.g. an unused `T_ROB1`) or reuse an existing SEMISTATIC slot instead of adding a new one.

4. **Resolve "routine name `main` is ambiguous".** Every kth `.mod` declares its own `PROC main()`, and so does ABB's factory `Module1` in every fresh task. Two `main`s in one task gives that error and blocks PP-to-Main. For every task you loaded kth code into, either:
   - **Unload `Module1`** (Program Editor → task → Modules → select `Module1` → File → Unload Module), or
   - **Rename its `main`** (Program Editor → `Module1` → Routines → `main` → Edit → Rename to `main_old`).

   If the error persists after that, you've put two kth `.mod` files with `main` into the same task — most often `GripperMotion_*` loaded next to `ROS_motion_*`. Move the gripper code into a dedicated hand task.

5. **PP to Main** on every modified task.
6. **Motors On.**
7. **Manual**: hold the enabling device. **Auto**: confirm permission to start.
8. **Press Play (▶)**.

### Step 3 — Verify and launch

Back in the container:

```bash
install_yumi_kth_servers --probe --profiles grippers   # both ports should now be "open"
nc -zv 192.168.125.1 80 13000 13002                    # belt-and-suspenders check
```

If all three ports are open, you can run the launch:

```bash
# Simulation only — Gazebo + MoveIt + RViz
roslaunch yumi_launch yumi_gazebo_traj_pos_control.launch

# Real robot — assumes the steps above are complete
roslaunch yumi_launch yumi_traj_pos_control.launch robot_ip:=192.168.125.1
```

`install_yumi_kth_servers --help` shows all flags (custom credentials, source dir, opt-in profiles). Adjust `robot_ip` to match the controller's XP23 IP; `ping -c 2 <ip>` is a fast sanity check before launching.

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

**`yumi_traj_pos_control.launch` floods with "failed to receive message length / not connected / bytes not sent"**
The gripper TCP client is retrying because tcp/13000 and tcp/13002 aren't listening. Either the kth-ros-pkg RAPID modules haven't been uploaded (run `install_yumi_kth_servers --probe`) or they've been uploaded but not loaded into running tasks at the pendant. See [Install RAPID server files on the controller](#install-rapid-server-files-on-the-controller-kth-driver) above for the full procedure. After loading, the probe should show tcp/13000 and tcp/13002 as `open`.

**`install_yumi_kth_servers` fails with 550 Permission denied on STOR**
Anonymous FTP is read-only on most IRC5 setups. Re-run with `--user "Default User" --pw robotics` (the factory account).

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

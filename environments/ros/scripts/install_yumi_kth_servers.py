#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
install_yumi_kth_servers
========================
FTP-upload the kth-ros-pkg/yumi RAPID modules onto a YuMi (IRC5) controller.

This is the ROS 1 / kth-ros-pkg/yumi analogue of install_yumi_servers, which
uploads yumipy's SERVER_LEFT/RIGHT modules. The two driver stacks use
DIFFERENT RAPID modules and different ports — they cannot share the
controller. Unload one before installing the other.

Profiles
--------
  rws        Arm motion via EGM. Needs RWS on tcp/80 and EGM on UDP.
             Loaded by yumi_traj_pos_control.launch / yumi_traj_vel_control.launch.
  grippers   Gripper TCP servers on tcp/13000 (command) and tcp/13002 (state).
             Needed whenever yumi_gripper_node is in the launch graph.
  abb_driver Legacy pure-TCP simple_message variant. Not used by the
             yumi_*_traj_*_control.launch files; opt in only if you know
             you need it.

Default is "rws,grippers" — exactly what yumi_traj_pos_control.launch expects.

Filename collisions
-------------------
RWS/ and Grippers/ each ship their OWN copies of ROS_common.sys,
ROS_messages.sys, and ROS_socket.sys (which differ in content). Uploading
both into the controller's HOME would overwrite. To avoid that we mkdir
HOME/yumi_kth/<profile>/ on the controller and STOR into the subdir.

Task assignments are NOT automated
----------------------------------
Several modules belong in background / semi-static tasks (Gripper_motionServer,
Gripper_stateServer, ROS_stateServer) whose names vary between controller
configurations. We do not guess — the script reports the conventional layout
and leaves PP-to-main / task wiring to the pendant operator.

Typical usage
-------------
    install_yumi_kth_servers --probe
    install_yumi_kth_servers --ip 192.168.0.50 --profiles rws,grippers,abb_driver
"""
from __future__ import print_function

import argparse
import ftplib
import os
import socket
import sys

DEFAULT_IP = "192.168.125.1"

# kth-ros-pkg/yumi/yumi_hw/rapid as cloned by the ROS 1 Dockerfile.
DEFAULT_SRC = "/opt/yumi_depends_ws/src/yumi/yumi_hw/rapid"

# Each profile maps a local source subdir (under DEFAULT_SRC) to a remote
# subdir under HOME/, the list of files to upload, and the TCP ports the
# resulting RAPID code will listen on (for --probe).
PROFILES = {
    "rws": {
        "src_subdir": "RWS",
        "remote_subdir": "yumi_kth/rws",
        "files": [
            "ROS_common.sys",
            "ROS_messages.sys",
            "ROS_socket.sys",
            "ROS_motion_left.mod",
            "ROS_motion_right.mod",
            "ROS_stateServer.mod",
        ],
        "probe_ports": [80],
    },
    "grippers": {
        "src_subdir": "Grippers",
        "remote_subdir": "yumi_kth/grippers",
        "files": [
            "ROS_common.sys",
            "ROS_messages.sys",
            "ROS_socket.sys",
            "HandDriver_left.sys",
            "HandDriver_right.sys",
            "GripperMotion_left.mod",
            "GripperMotion_right.mod",
            "Gripper_motionServer.mod",
            "Gripper_stateServer.mod",
        ],
        "probe_ports": [13000, 13002],
    },
    "abb_driver": {
        "src_subdir": "ABB_driver",
        "remote_subdir": "yumi_kth/abb",
        "files": [
            "ROS_common.sys",
            "ROS_messages.sys",
            "ROS_socket.sys",
            "ROS_motion_left.mod",
            "ROS_motion_right.mod",
            "ROS_motionServer_left.mod",
            "ROS_motionServer_right.mod",
            "ROS_stateServer_left.mod",
            "ROS_stateServer_right.mod",
        ],
        # No reliable port convention for the legacy driver — left empty so
        # --probe is silent for this profile.
        "probe_ports": [],
    },
}


# ---------------------------------------------------------------------------
# FTP plumbing
# ---------------------------------------------------------------------------

def _mkdir_and_cwd_relative(ftp, path):
    """For each path component, MKD then CWD relative to the current dir.

    IRC5's FTP server confines you to your login directory (HOME). Absolute
    paths like /yumi_kth fail with 550 because they try to act on the
    filesystem root. python_sdk's install_yumi_servers sidesteps this by
    STOR-ing into the current directory; we extend that by mkdir-ing
    subdirs *relative to HOME* and walking into them.
    """
    for part in path.split("/"):
        if not part:
            continue
        try:
            ftp.mkd(part)
        except ftplib.error_perm as e:
            # 550 here is "File exists" (IRC5 reuses 550 for several errors).
            # Anything else is a real failure.
            if "550" not in str(e):
                raise
        ftp.cwd(part)


def upload_profile(ftp, src_root, name, profile, home_pwd):
    """Upload one profile, then cwd back to `home_pwd` for the next caller."""
    src_dir = os.path.join(src_root, profile["src_subdir"])
    remote_subdir = profile["remote_subdir"]

    if not os.path.isdir(src_dir):
        print("[skip] %s — source dir %s missing" % (name, src_dir))
        return False

    try:
        print("[ftp] mkdir+cwd ./%s  (relative to %s)" % (remote_subdir, home_pwd))
        _mkdir_and_cwd_relative(ftp, remote_subdir)

        for fname in profile["files"]:
            local = os.path.join(src_dir, fname)
            if not os.path.isfile(local):
                print("[warn] %s: %s missing locally — skipping" % (name, fname))
                continue
            with open(local, "rb") as fh:
                print("[ftp] STOR ./%s/%s" % (remote_subdir, fname))
                try:
                    ftp.storbinary("STOR %s" % fname, fh)
                except ftplib.error_perm as exc:
                    msg = str(exc)
                    hint = ""
                    if "550" in msg:
                        hint = ("\n[hint] 550 = controller refused the write. "
                                "Anonymous FTP is read-only on most IRC5 setups. "
                                "Re-run with: --user 'Default User' --pw robotics")
                    sys.exit("[err] STOR %s failed: %s%s" % (fname, msg, hint))
    finally:
        # Return to HOME so the next profile starts from a known directory.
        try:
            ftp.cwd(home_pwd)
        except ftplib.error_perm:
            pass

    return True


# ---------------------------------------------------------------------------
# Port probe
# ---------------------------------------------------------------------------

def probe_ports(ip, ports):
    for port in ports:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        result = "open"
        try:
            s.connect((ip, port))
        except socket.error as e:
            result = str(e)
        finally:
            s.close()
        print("[probe] %s:%d -> %s" % (ip, port, result))


# ---------------------------------------------------------------------------
# Pendant steps printer
# ---------------------------------------------------------------------------

def _print_pendant_steps(uploaded):
    print("")
    print("Next steps at the pendant (hardware safety interlocks):")
    print("  Files now live under HOME/yumi_kth/<profile>/ on the controller.")
    print("")
    print("  1. Unload any conflicting modules first. yumipy's SERVER_LEFT /")
    print("     SERVER_RIGHT must be unloaded from T_ROB_L / T_ROB_R or both")
    print("     stacks will fight over the same tasks.")
    print("")
    if "rws" in uploaded:
        print("  RWS / EGM (arm motion):")
        print("    - Load HOME/yumi_kth/rws/ROS_motion_left.mod    into T_ROB_L")
        print("    - Load HOME/yumi_kth/rws/ROS_motion_right.mod   into T_ROB_R")
        print("    - Load the matching ROS_common.sys, ROS_messages.sys,")
        print("      ROS_socket.sys alongside each motion module.")
        print("    - Load ROS_stateServer.mod into a background/semi-static")
        print("      task (or T_ROB_L if no dedicated state task exists).")
        print("")
    if "grippers" in uploaded:
        print("  Grippers:")
        print("    - Load GripperMotion_left.mod  + HandDriver_left.sys  into T_ROB_L")
        print("    - Load GripperMotion_right.mod + HandDriver_right.sys into T_ROB_R")
        print("    - Load Gripper_motionServer.mod and Gripper_stateServer.mod into")
        print("      background tasks. These listen on tcp/13000 and tcp/13002.")
        print("    - Load the matching ROS_common.sys / ROS_messages.sys /")
        print("      ROS_socket.sys (the Grippers/ copies, NOT the RWS/ copies).")
        print("")
    if "abb_driver" in uploaded:
        print("  Legacy ABB driver:")
        print("    - Inspect yumi_hw/rapid/ABB_driver/ for module layout.")
        print("    - Not used by yumi_*_traj_*_control.launch — opt-in only.")
        print("")
    print("  2. PP to Main on every modified task.")
    print("  3. Motors On.")
    print("  4. Manual: hold the enabling device. Auto: confirm permission to start.")
    print("  5. Press Play.")
    print("")
    print("  Verify (from inside this container, replace IP if not default):")
    if "rws" in uploaded:
        print("    nc -zv 192.168.125.1 80              # RWS HTTP")
    if "grippers" in uploaded:
        print("    nc -zv 192.168.125.1 13000 13002     # gripper TCP")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(
        description="FTP-upload kth-ros-pkg/yumi RAPID modules to a YuMi controller.")
    p.add_argument("--ip", default=DEFAULT_IP,
                   help="Controller IP (default %(default)s)")
    p.add_argument("--user", default="Default User",
                   help="FTP user (default %(default)r — IRC5 factory account)")
    p.add_argument("--pw", default="robotics",
                   help="FTP password (default %(default)r — IRC5 factory password)")
    p.add_argument("--src-dir", default=DEFAULT_SRC,
                   help="Local rapid/ directory containing RWS/ Grippers/ ABB_driver/ "
                        "(default %(default)s)")
    p.add_argument("--profiles", default="rws,grippers",
                   help="Comma-separated profiles. Choices: %s. "
                        "Default matches yumi_traj_pos_control.launch." %
                        ", ".join(PROFILES))
    p.add_argument("--probe", action="store_true",
                   help="After upload, TCP-probe the ports each uploaded profile will listen on.")
    args = p.parse_args()

    requested = [name.strip() for name in args.profiles.split(",") if name.strip()]
    unknown = [n for n in requested if n not in PROFILES]
    if unknown:
        sys.exit("[err] unknown profile(s): %s — valid: %s" %
                 (", ".join(unknown), ", ".join(PROFILES)))

    print("[ftp] connect %s@%s" % (args.user, args.ip))
    try:
        ftp = ftplib.FTP(args.ip, timeout=10)
        ftp.login(args.user, args.pw)
    except ftplib.all_errors as e:
        # ftplib.all_errors already includes socket.error / OSError / EOFError.
        sys.exit("[err] FTP connect/login failed: %s" % e)

    try:
        try:
            home_pwd = ftp.pwd()
            print("[ftp] remote pwd: %s" % home_pwd)
        except ftplib.error_perm:
            # Fall back to "." which the IRC5 server interprets as HOME.
            home_pwd = "."

        uploaded = []
        for name in requested:
            if upload_profile(ftp, args.src_dir, name, PROFILES[name], home_pwd):
                uploaded.append(name)
    finally:
        try:
            ftp.quit()
        except Exception:
            pass

    if args.probe and uploaded:
        all_ports = []
        for name in uploaded:
            all_ports.extend(PROFILES[name]["probe_ports"])
        if all_ports:
            print("")
            probe_ports(args.ip, all_ports)

    _print_pendant_steps(uploaded)


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
install_yumi_servers
====================
Push yumipy's SERVER_LEFT.mod / SERVER_RIGHT.mod onto a YuMi (IRC5) controller.

What this script does
---------------------
1. FTP-uploads SERVER_LEFT.mod and SERVER_RIGHT.mod to the controller's
   HOME directory (anonymous FTP works on the XP23 service port by default).
2. Optionally, with --rws, uses Robot Web Services over HTTP to:
     - Request mastership
     - Load each module into its RAPID task (T_ROB_L / T_ROB_R)
     - Reset the program pointer to main on each task
     - Release mastership
3. Reports which manual steps still need to happen at the pendant
   (mode switch, motors-on, dead-man, Play). These are safety interlocks
   that cannot be bypassed from software, by design.

Typical usage (default IP, anonymous FTP, no RWS)
-------------------------------------------------
    install_yumi_servers

With RWS automation (controller already in Auto mode helps but isn't required
just to load modules):
    install_yumi_servers --rws --rws-user "Default User" --rws-pw robotics

Custom IP:
    install_yumi_servers --ip 192.168.0.50
"""
from __future__ import print_function

import argparse
import ftplib
import os
import sys

DEFAULT_IP = "192.168.125.1"
DEFAULT_RAPID_DIR = "/opt/yumipy/RAPID"

# (file, RAPID task name, expected listening port)
MODULES = [
    ("SERVER_LEFT.mod",  "T_ROB_L", 5000),
    ("SERVER_RIGHT.mod", "T_ROB_R", 5001),
]


# ---------------------------------------------------------------------------
# FTP upload (always run)
# ---------------------------------------------------------------------------

def upload_via_ftp(ip, user, pw, src_dir):
    print("[ftp] connect %s@%s" % (user, ip))
    ftp = ftplib.FTP(ip, timeout=10)
    ftp.login(user, pw)
    # Anonymous FTP on RW6 lands directly in the controller HOME dir, so no
    # cwd is needed. Print pwd so the user can see where files end up.
    try:
        print("[ftp] remote pwd: %s" % ftp.pwd())
    except ftplib.error_perm:
        pass
    for mod_name, _task, _port in MODULES:
        local = os.path.join(src_dir, mod_name)
        if not os.path.isfile(local):
            sys.exit("[err] missing %s — is yumipy installed in this image?" % local)
        with open(local, "rb") as fh:
            print("[ftp] STOR %s" % mod_name)
            try:
                ftp.storbinary("STOR %s" % mod_name, fh)
            except ftplib.error_perm as exc:
                msg = str(exc)
                hint = ""
                if "550" in msg:
                    hint = ("\n[hint] 550 = controller refused the write. "
                            "Anonymous FTP is read-only on most IRC5 controllers. "
                            "Re-run with the factory credentials: "
                            "--user 'Default User' --pw robotics")
                sys.exit("[err] STOR %s failed: %s%s" % (mod_name, msg, hint))
    ftp.quit()
    print("[ftp] upload complete")


# ---------------------------------------------------------------------------
# Robot Web Services (optional)
# ---------------------------------------------------------------------------

def rws_load_and_pp(ip, user, pw):
    """Load each module into its task and PP-to-main via RWS.

    Verified against RobotWare 6.06. Endpoint paths can drift between RW
    minor versions — if a call returns HTTP 4xx, check the RWS reference for
    your RW version and adjust the URL fragments below.
    """
    try:
        from urllib2 import (HTTPDigestAuthHandler, HTTPCookieProcessor,
                             Request, build_opener, HTTPError)
        from cookielib import CookieJar
    except ImportError:
        sys.exit("[rws] urllib2/cookielib unavailable — run me under Python 2")

    base = "http://%s" % ip
    cj = CookieJar()
    auth = HTTPDigestAuthHandler()
    auth.add_password("Robot Web Services", base, user, pw)
    opener = build_opener(auth, HTTPCookieProcessor(cj))

    def post(path, data=""):
        req = Request(base + path, data=data.encode("ascii"))
        req.get_method = lambda: "POST"
        req.add_header("Accept", "application/xhtml+xml;v=2.0")
        try:
            return opener.open(req, timeout=10).read()
        except HTTPError as e:
            sys.stderr.write("[rws] %s -> HTTP %s\n%s\n" %
                             (path, e.code, e.read()))
            raise

    print("[rws] requesting mastership")
    post("/rw/mastership?action=request")
    try:
        for mod_name, task, _port in MODULES:
            remote_path = "$HOME/%s" % mod_name
            print("[rws] load %s into %s" % (remote_path, task))
            post("/rw/rapid/tasks/%s/loadmod?mastership=implicit" % task,
                 data="modulepath=%s&replace=true" % remote_path)
            print("[rws] PP to main on %s" % task)
            post("/rw/rapid/tasks/%s/pcp?mastership=implicit" % task)
    finally:
        print("[rws] releasing mastership")
        try:
            post("/rw/mastership?action=release")
        except Exception:  # pragma: no cover — best-effort cleanup
            pass


# ---------------------------------------------------------------------------
# Quick connectivity check
# ---------------------------------------------------------------------------

def probe_ports(ip):
    """Light TCP probe of the two RAPID server ports — purely informational."""
    import socket
    for _mod, _task, port in MODULES:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        result = "open"
        try:
            s.connect((ip, port))
        except socket.error as e:
            result = str(e)
        finally:
            s.close()
        print("[probe] tcp/%d -> %s" % (port, result))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(
        description="Install yumipy SERVER_*.mod files on a YuMi controller.")
    p.add_argument("--ip", default=DEFAULT_IP,
                   help="Controller IP (default %(default)s)")
    p.add_argument("--user", default="Default User",
                   help="FTP user (default %(default)r — IRC5 factory account)")
    p.add_argument("--pw",   default="robotics",
                   help="FTP password (default %(default)r — IRC5 factory password)")
    p.add_argument("--src-dir", default=DEFAULT_RAPID_DIR,
                   help="Local directory containing SERVER_*.mod (default %(default)s)")
    p.add_argument("--rws", action="store_true",
                   help="After upload, also load modules into tasks and PP-to-main via RWS.")
    p.add_argument("--rws-user", default="Default User",
                   help="RWS username (default %(default)r)")
    p.add_argument("--rws-pw",   default="robotics",
                   help="RWS password (default %(default)r)")
    p.add_argument("--probe", action="store_true",
                   help="Probe TCP 5000/5001 after the upload to confirm the servers are listening.")
    args = p.parse_args()

    upload_via_ftp(args.ip, args.user, args.pw, args.src_dir)

    if args.rws:
        rws_load_and_pp(args.ip, args.rws_user, args.rws_pw)

    if args.probe:
        probe_ports(args.ip)

    print("")
    print("Next steps at the pendant (one-time, hardware safety interlocks):")
    print("  1. Activate both T_ROB_L and T_ROB_R tasks (Quickset > Tasks).")
    if not args.rws:
        print("  2. Load SERVER_LEFT.mod into T_ROB_L and SERVER_RIGHT.mod into T_ROB_R")
        print("     (Program Editor > Modules > File > Load Module).")
        print("  3. PP to Main on each task.")
    print("  %d. Motors On." % (4 if not args.rws else 2))
    print("  %d. Manual: hold the enabling device. Auto: confirm permission to start." %
          (5 if not args.rws else 3))
    print("  %d. Press Play. Then verify with: nc -zv %s 5000 5001" %
          (6 if not args.rws else 4, args.ip))


if __name__ == "__main__":
    main()

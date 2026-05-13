#!/usr/bin/env python3
"""Convert the YuMi URDF (OrebroUniversity layout) to MJCF for MuJoCo.

Runs once at Docker build time. The URDF references meshes via
`package://yumi_description/meshes/...`, which MuJoCo's URDF loader does
not resolve. This script rewrites those refs to absolute paths inside the
container and uses mujoco.MjModel.from_xml_path to compile the URDF, then
saves the result as MJCF. The scene wrapper in sim/yumi_scene.xml includes
this MJCF and adds a floor, lights, and an overhead camera.

The repo has historically shipped multiple URDFs (yumi.urdf, yumi_grippers.urdf,
etc.) and a yumi_description package directory. The script searches
deterministically and prefers the grippers variant when present so the
simulated robot matches what an operator sees on the real cell.
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path

import mujoco


URDF_PREFERENCE = (
    "yumi_grippers.urdf",
    "yumi.urdf",
)

PACKAGE_REGEX = re.compile(r'package://yumi_description/')

# Injected directly after <robot ...> so MuJoCo's URDF loader picks up
# compiler hints when it parses the file. Three settings matter:
#   strippath="false"   keep our absolute mesh paths (default for URDF
#                       mode is TRUE — strips path components and looks
#                       for the basename in meshdir, which is why a
#                       bare-rewrite was still failing).
#   balanceinertia      auto-correct inertia matrices URDFs commonly
#                       ship with slightly invalid eigenvalues.
#   discardvisual=false keep collision *and* visual geoms; MuJoCo's
#                       default in URDF mode is to drop visuals.
MUJOCO_HINT = (
    '\n  <mujoco>\n'
    '    <compiler strippath="false" balanceinertia="true" '
    'discardvisual="false"/>\n'
    '  </mujoco>'
)
ROBOT_OPEN_REGEX = re.compile(r'(<robot\b[^>]*>)')


def find_description_root(src_root: Path) -> Path:
    """Locate the yumi_description package inside the cloned source tree."""
    candidates = [
        src_root / "yumi_description",
        src_root / "yumi" / "yumi_description",
    ]
    candidates += list(src_root.glob("**/yumi_description"))
    for c in candidates:
        if (c / "meshes").is_dir() and (c / "urdf").is_dir():
            return c.resolve()
    raise FileNotFoundError(
        f"Could not find yumi_description package under {src_root}. "
        "Did the upstream layout change?"
    )


def find_urdf(description: Path) -> Path:
    urdf_dir = description / "urdf"
    for name in URDF_PREFERENCE:
        p = urdf_dir / name
        if p.is_file():
            return p
    urdfs = sorted(urdf_dir.glob("*.urdf"))
    if urdfs:
        return urdfs[0]
    raise FileNotFoundError(f"No .urdf found under {urdf_dir}")


def rewrite_package_refs(urdf_text: str, description: Path) -> str:
    """Make the URDF loadable by MuJoCo with absolute mesh paths.

    Two transforms:
      1. `package://yumi_description/` -> the absolute on-disk path.
      2. Inject `<mujoco><compiler strippath="false" .../></mujoco>`
         right after the `<robot>` tag so MuJoCo stops dropping path
         components.

    Without #2, MuJoCo's URDF loader looks for `body.stl` (basename only)
    in the URDF's directory and fails. `file://` URIs don't help — the
    parser doesn't recognize the scheme and falls back to the same
    basename-in-meshdir lookup.
    """
    rewritten = PACKAGE_REGEX.sub(f"{description}/", urdf_text)
    match = ROBOT_OPEN_REGEX.search(rewritten)
    if not match:
        raise RuntimeError("URDF does not contain a <robot> tag")
    return ROBOT_OPEN_REGEX.sub(match.group(1) + MUJOCO_HINT, rewritten, count=1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", required=True, type=Path,
                    help="Cloned OrebroUniversity/yumi repo root")
    ap.add_argument("--out-dir", required=True, type=Path,
                    help="Directory to write the prepared URDF and MJCF into")
    args = ap.parse_args()

    description = find_description_root(args.src_root)
    urdf_path = find_urdf(description)
    print(f"[build_yumi_mjcf] using description: {description}")
    print(f"[build_yumi_mjcf] using URDF:        {urdf_path}")

    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Mirror meshes next to the prepared URDF so the absolute paths stay
    # stable even if the source tree is later cleaned. Symlink to avoid
    # bloating the image.
    mesh_link = args.out_dir / "meshes"
    if mesh_link.exists() or mesh_link.is_symlink():
        if mesh_link.is_symlink() or mesh_link.is_file():
            mesh_link.unlink()
        else:
            shutil.rmtree(mesh_link)
    mesh_link.symlink_to(description / "meshes")

    prepared_urdf = args.out_dir / "yumi_prepared.urdf"
    raw = urdf_path.read_text()
    rewritten = rewrite_package_refs(raw, description)
    prepared_urdf.write_text(rewritten)
    print(f"[build_yumi_mjcf] wrote prepared URDF: {prepared_urdf}")

    # Compile through MuJoCo so we fail loudly here (at build time) instead
    # of at first viewer launch. The resulting MJCF is what yumi_scene.xml
    # includes.
    try:
        model = mujoco.MjModel.from_xml_path(str(prepared_urdf))
    except Exception as e:
        print(f"[build_yumi_mjcf] mujoco compile failed: {e}", file=sys.stderr)
        return 2

    print(f"[build_yumi_mjcf] compiled model: {model.nq} dofs, "
          f"{model.nbody} bodies, {model.ngeom} geoms")

    mjcf_path = args.out_dir / "yumi.mjcf"
    mujoco.mj_saveLastXML(str(mjcf_path), model)
    print(f"[build_yumi_mjcf] saved MJCF: {mjcf_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

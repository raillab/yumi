#!/usr/bin/env bash
# Build and run the YuMi MuJoCo + ROS 2 development container.
#
# WSL2/WSLg-friendly: forwards both the X11 socket and /mnt/wslg so MuJoCo's
# GLFW viewer and RViz 2 render through Windows' native compositor. On a
# plain Linux host the WSL bits are silently skipped (the mount is just
# missing) and standard X11 forwarding takes over.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
WORK_DIR="${YUMI_WORK_DIR:-${HERE}/work}"
IMAGE_TAG="yumi-mujoco:humble"

mkdir -p "${WORK_DIR}"

echo "[build] ${IMAGE_TAG}"
docker build -f "${HERE}/Dockerfile" -t "${IMAGE_TAG}" "${HERE}"

if command -v xhost >/dev/null 2>&1; then
    xhost +local:root >/dev/null 2>&1 || true
fi

# Detect WSLg. /mnt/wslg only exists inside WSL2 with the GUI features
# enabled (Windows 11 by default; recent Windows 10 with the optional WSLg
# install). When present we mount it through so Qt/GLFW pick up the same
# Wayland + X servers that Windows already runs for us.
WSLG_ARGS=()
if [[ -d /mnt/wslg ]]; then
    WSLG_ARGS=(
        --volume /mnt/wslg:/mnt/wslg
        --env "WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}"
        --env "XDG_RUNTIME_DIR=/mnt/wslg/runtime-dir"
        --env "PULSE_SERVER=${PULSE_SERVER:-/mnt/wslg/PulseServer}"
    )
fi

# Rendering backend. WSL's D3D12 GPU passthrough (route GLX -> Mesa d3d12
# -> /dev/dxg) is unreliable inside Docker: Mesa loads the driver but the
# kernel-side dxg handle drops mid-session ("D3D12: Removing Device" then
# "BadAccess on X_GLXMakeCurrent"). Software rendering with llvmpipe is
# the robust default — the YuMi scene runs comfortably on a modern CPU.
#
# To try the GPU path anyway (sometimes works on Windows 11 24H2 + recent
# Mesa): export YUMI_USE_GPU=1 before running this script.
RENDER_ARGS=(--env LIBGL_ALWAYS_SOFTWARE=1)
if [[ "${YUMI_USE_GPU:-0}" == "1" && -e /dev/dxg && -d /usr/lib/wsl/lib ]]; then
    RENDER_ARGS=(
        --device=/dev/dxg
        --volume /usr/lib/wsl:/usr/lib/wsl:ro
        --env "LD_LIBRARY_PATH=/usr/lib/wsl/lib"
    )
fi

# --gpus all is for CUDA workloads (MuJoCo MJX in the future), separate
# from the OpenGL/D3D12 path above. Only enabled when the docker daemon
# has the nvidia runtime registered.
GPU_ARGS=()
if command -v nvidia-smi >/dev/null 2>&1 && docker info 2>/dev/null \
       | grep -qi 'nvidia'; then
    GPU_ARGS=(--gpus all)
fi

# Only forward XAUTHORITY if the host actually has one pointing at a real
# file. WSLg manages auth internally (XAUTHORITY is empty on the host), so
# leaving the variable unset lets MuJoCo's Xlib client fall back to the
# socket's peer credentials instead of looking up a non-existent cookie.
XAUTH_ARGS=()
if [[ -n "${XAUTHORITY:-}" && -f "${XAUTHORITY}" ]]; then
    XAUTH_ARGS=(
        --env "XAUTHORITY=${XAUTHORITY}"
        --volume "${XAUTHORITY}:${XAUTHORITY}:ro"
    )
fi

echo "[run] ${IMAGE_TAG} (workspace: ${WORK_DIR})"
# --ipc=host is the load-bearing flag for MuJoCo + Docker + X11. Without
# it the container's IPC namespace blocks MIT-SHM, and GLFW's Xlib calls
# trip "BadAccess (attempt to access private resource denied)" on the
# first window creation. QT_X11_NO_MITSHM only silences Qt apps (RViz);
# GLFW has no equivalent toggle.
docker run -it --rm \
    --name yumi-mujoco \
    --network host \
    --ipc=host \
    --env "DISPLAY=${DISPLAY:-:0}" \
    --env QT_X11_NO_MITSHM=1 \
    --env MUJOCO_GL=osmesa \
    --volume /tmp/.X11-unix:/tmp/.X11-unix:rw \
    --volume "${WORK_DIR}:/work" \
    "${XAUTH_ARGS[@]}" \
    "${WSLG_ARGS[@]}" \
    "${RENDER_ARGS[@]}" \
    "${GPU_ARGS[@]}" \
    "${IMAGE_TAG}"
x
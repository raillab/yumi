#!/usr/bin/env bash
# Build and run the YuMi ROS 1 (Kinetic) development container.
# Mounts ./work as /work and forwards X11 so RViz / Gazebo / MoveIt panels open
# on the host display.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
WORK_DIR="${YUMI_WORK_DIR:-${HERE}/work}"
IMAGE_TAG="yumi-ros:kinetic"

mkdir -p "${WORK_DIR}"

echo "[build] ${IMAGE_TAG}"
docker build -f "${HERE}/Dockerfile" -t "${IMAGE_TAG}" "${HERE}"

# X11 access from a container running as root requires explicit allowlisting
# on the host. This is a no-op outside of an X session.
if command -v xhost >/dev/null 2>&1; then
    xhost +local:root >/dev/null 2>&1 || true
fi

echo "[run] ${IMAGE_TAG} (workspace: ${WORK_DIR})"
docker run -it --rm \
    --name yumi-ros \
    --network host \
    --env "DISPLAY=${DISPLAY:-:0}" \
    --env QT_X11_NO_MITSHM=1 \
    --env "XAUTHORITY=${XAUTHORITY:-/root/.Xauthority}" \
    --volume /tmp/.X11-unix:/tmp/.X11-unix:rw \
    --volume "${WORK_DIR}:/work" \
    "${IMAGE_TAG}"

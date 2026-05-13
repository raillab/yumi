#!/usr/bin/env bash
# Build and run the YuMi Python SDK (Py2 + yumipy) development container.
# Mounts ./work as /work so scripts edited on the host are immediately
# available inside the container (and vice versa).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
WORK_DIR="${YUMI_WORK_DIR:-${HERE}/work}"
IMAGE_TAG="yumi-dev:py2"

mkdir -p "${WORK_DIR}"

echo "[build] ${IMAGE_TAG}"
docker build -f "${HERE}/Dockerfile" -t "${IMAGE_TAG}" "${HERE}"

echo "[run] ${IMAGE_TAG} (workspace: ${WORK_DIR})"
docker run -it --rm \
    --name yumi-dev \
    --network host \
    --volume "${WORK_DIR}:/work" \
    "${IMAGE_TAG}"

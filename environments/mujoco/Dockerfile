# ----------------------------------------------------------------------------
# YuMi MuJoCo Environment (Ubuntu 22.04 + ROS 2 Humble + MuJoCo 3 + MoveIt 2)
#
# SOTA simulation flavor: MuJoCo 3 (current state-of-the-art for fast,
# contact-rich rigid-body sim) driving the YuMi URDF, bridged into ROS 2
# Humble so MoveIt 2, ros2_control, and the existing perception toolchain
# work the same way they do against the real controller.
#
# Why MuJoCo (not Gazebo / Isaac):
#   - Contact stability and speed beat Gazebo Classic for manipulation.
#   - CPU-friendly (Isaac Sim needs an NVIDIA GPU + nvidia-container-toolkit).
#   - Same model can later be lifted into MuJoCo MJX (JAX) for batched RL.
#
# The container converts the OrebroUniversity YuMi URDF to MJCF at build
# time and wraps it in a scene file that adds a floor, lights, and a fixed
# overhead camera so the bridge can publish /camera/image_raw out of the box.
# ----------------------------------------------------------------------------
FROM osrf/ros:humble-desktop

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    YUMI_WS=/opt/yumi_ws \
    YUMI_SIM=/opt/yumi_sim \
    ROS_DISTRO=humble \
    QT_X11_NO_MITSHM=1 \
    PYTHONUNBUFFERED=1 \
    MUJOCO_GL=osmesa

# --- System packages -------------------------------------------------------
# OpenGL/EGL/GLFW for MuJoCo's viewer, plus the ROS 2 packages we need for
# MoveIt 2, ros2_control, perception, and the bridge node.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    wget \
    ca-certificates \
    build-essential \
    cmake \
    pkg-config \
    python3-pip \
    python3-colcon-common-extensions \
    python3-vcstool \
    python3-rosdep \
    mesa-utils \
    x11-apps \
    libgl1-mesa-glx \
    libgl1-mesa-dri \
    libglfw3 \
    libegl1 \
    libosmesa6 \
    libxi6 libxcursor1 libxinerama1 libxrandr2 \
    iputils-ping \
    net-tools \
    ros-${ROS_DISTRO}-moveit \
    ros-${ROS_DISTRO}-moveit-resources \
    ros-${ROS_DISTRO}-moveit-servo \
    ros-${ROS_DISTRO}-moveit-visual-tools \
    ros-${ROS_DISTRO}-ros2-control \
    ros-${ROS_DISTRO}-ros2-controllers \
    ros-${ROS_DISTRO}-controller-manager \
    ros-${ROS_DISTRO}-joint-state-broadcaster \
    ros-${ROS_DISTRO}-joint-state-publisher \
    ros-${ROS_DISTRO}-joint-state-publisher-gui \
    ros-${ROS_DISTRO}-joint-trajectory-controller \
    ros-${ROS_DISTRO}-xacro \
    ros-${ROS_DISTRO}-robot-state-publisher \
    ros-${ROS_DISTRO}-rviz2 \
    ros-${ROS_DISTRO}-tf-transformations \
    ros-${ROS_DISTRO}-cv-bridge \
    ros-${ROS_DISTRO}-image-transport \
 && rm -rf /var/lib/apt/lists/*

# --- Python deps -----------------------------------------------------------
# MuJoCo 3.x ships official wheels for Linux/x86_64 on PyPI. Pin a recent
# release that matches the API used in scripts/build_yumi_mjcf.py and
# sim/yumi_sim_node.py. Override at build time with --build-arg.
ARG MUJOCO_VERSION=3.2.7
RUN pip install --no-cache-dir \
      "mujoco==${MUJOCO_VERSION}" \
      "numpy<2" \
      scipy \
      opencv-python-headless \
      glfw

# rosdep was already initialized by the base image.
RUN rosdep update --rosdistro=${ROS_DISTRO}

# --- YuMi description ------------------------------------------------------
# OrebroUniversity/yumi ships a plain (non-xacro) URDF plus meshes. The repo
# is the same one used in environments/ros2/, so the description stays in
# sync across the two environments.
ARG YUMI_DESCRIPTION_REPO=https://github.com/OrebroUniversity/yumi.git
ARG YUMI_DESCRIPTION_REF=master

RUN mkdir -p ${YUMI_SIM} \
 && git clone "${YUMI_DESCRIPTION_REPO}" ${YUMI_SIM}/yumi_src \
 && (cd ${YUMI_SIM}/yumi_src && git checkout "${YUMI_DESCRIPTION_REF}")

# Build helper: rewrite package:// refs to absolute paths and convert the
# URDF to MJCF. Run inside the container so a model conversion failure is
# loud and reproducible.
COPY scripts/build_yumi_mjcf.py /usr/local/bin/build_yumi_mjcf
RUN chmod +x /usr/local/bin/build_yumi_mjcf \
 && build_yumi_mjcf \
        --src-root ${YUMI_SIM}/yumi_src \
        --out-dir ${YUMI_SIM}/model \
 || (echo "[fatal] URDF -> MJCF conversion failed; see log above" && exit 1)

# Scene wrapper (floor + lights + overhead camera) and the ROS 2 bridge node.
COPY sim/yumi_scene.xml ${YUMI_SIM}/model/yumi_scene.xml
COPY sim/yumi_sim_node.py ${YUMI_SIM}/yumi_sim_node.py
COPY launch/yumi_mujoco.launch.py ${YUMI_SIM}/launch/yumi_mujoco.launch.py
RUN chmod +x ${YUMI_SIM}/yumi_sim_node.py

# --- ROS 2 workspace placeholder ------------------------------------------
# Empty workspace so users can drop custom packages (MoveIt configs,
# perception nodes, controllers) under /work/src and colcon build.
RUN mkdir -p ${YUMI_WS}/src /work

# --- Shell setup -----------------------------------------------------------
RUN echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc \
 && echo "[ -f ${YUMI_WS}/install/setup.bash ] && source ${YUMI_WS}/install/setup.bash" >> /root/.bashrc \
 && echo "export YUMI_SIM=${YUMI_SIM}" >> /root/.bashrc \
 && echo "alias yumi-sim='python3 ${YUMI_SIM}/yumi_sim_node.py'" >> /root/.bashrc \
 && echo "alias yumi-launch='ros2 launch ${YUMI_SIM}/launch/yumi_mujoco.launch.py'" >> /root/.bashrc \
 && echo "[ -d /work ] && cd /work" >> /root/.bashrc

WORKDIR /work
CMD ["/bin/bash"]

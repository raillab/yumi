# ----------------------------------------------------------------------------
# YuMI ROS 2 Environment (Ubuntu 22.04 + ROS 2 Humble)
#
# Humble is the current ROS 2 LTS (EOL May 2027). It pairs MoveIt 2,
# ros2_control, and the community ABB ROS 2 driver. YuMi support in ROS 2 is
# less mature than ROS 1 — there is no first-party ABB IRB 14000 ROS 2 driver
# from ABB, so this image bundles the community packages and a workspace
# scaffold that you can extend.
# ----------------------------------------------------------------------------
FROM osrf/ros:humble-desktop

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    YUMI_WS=/opt/yumi_ws \
    ROS_DISTRO=humble \
    QT_X11_NO_MITSHM=1

# Tooling + MoveIt 2 + ros2_control + visualization deps.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    wget \
    ca-certificates \
    build-essential \
    cmake \
    python3-pip \
    python3-colcon-common-extensions \
    python3-vcstool \
    python3-rosdep \
    mesa-utils \
    x11-apps \
    libgl1-mesa-glx \
    libgl1-mesa-dri \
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
    ros-${ROS_DISTRO}-position-controllers \
    ros-${ROS_DISTRO}-velocity-controllers \
    ros-${ROS_DISTRO}-effort-controllers \
    ros-${ROS_DISTRO}-xacro \
    ros-${ROS_DISTRO}-robot-state-publisher \
    ros-${ROS_DISTRO}-rviz2 \
    ros-${ROS_DISTRO}-tf-transformations \
    ros-${ROS_DISTRO}-gazebo-ros-pkgs \
    ros-${ROS_DISTRO}-gazebo-ros2-control \
 && rm -rf /var/lib/apt/lists/*

# Initialize rosdep (the base image already runs `rosdep init` once; ignore
# the resulting "already initialized" error).
RUN rosdep update --rosdistro=${ROS_DISTRO}

# Workspace bootstrap.
RUN mkdir -p ${YUMI_WS}/src
WORKDIR ${YUMI_WS}/src

# YuMi-related ROS 2 sources. ROS 2 YuMi support is community-driven — these
# refs are best-effort and may need updating as the ecosystem evolves.
# Override any of them with --build-arg <NAME>=<sha> at build time.
ARG ABB_ROS2_REPO=https://github.com/ros-industrial/abb_ros2.git
ARG ABB_ROS2_REF=main
ARG ABB_DRIVER_REPO=https://github.com/ros-industrial/abb_robot_driver_interfaces.git
ARG ABB_DRIVER_REF=main
ARG YUMI_DESCRIPTION_REPO=https://github.com/OrebroUniversity/yumi.git
ARG YUMI_DESCRIPTION_REF=master

# Best-effort clone — if any upstream is unavailable we continue so the user
# can drop their own packages into /opt/yumi_ws/src and rebuild.
RUN set -eux; \
    git clone "${ABB_ROS2_REPO}" abb_ros2 && (cd abb_ros2 && git checkout "${ABB_ROS2_REF}") || \
        echo "[warn] abb_ros2 clone failed — continuing"; \
    git clone "${ABB_DRIVER_REPO}" abb_robot_driver_interfaces && \
        (cd abb_robot_driver_interfaces && git checkout "${ABB_DRIVER_REF}") || \
        echo "[warn] abb_robot_driver_interfaces clone failed — continuing"; \
    git clone "${YUMI_DESCRIPTION_REPO}" yumi_description && \
        (cd yumi_description && git checkout "${YUMI_DESCRIPTION_REF}") || \
        echo "[warn] yumi_description clone failed — continuing"

# Local overlay packages live in the repo (under environments/ros2/overlay/)
# and are layered on top of the upstream clones. yumi_bringup ships the
# display.launch.py that the upstream ROS 1 yumi_description package omits.
COPY overlay/src ${YUMI_WS}/src/

# Resolve dependencies (best-effort) and build. We keep the build step
# tolerant because ROS 2 YuMi packages frequently need user patches.
WORKDIR ${YUMI_WS}
RUN apt-get update \
 && rosdep install --from-paths src --ignore-src -r -y --rosdistro=${ROS_DISTRO} || \
        echo "[warn] rosdep install reported missing dependencies" \
 && rm -rf /var/lib/apt/lists/*

RUN /bin/bash -lc "source /opt/ros/${ROS_DISTRO}/setup.bash && colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release" \
 || echo "[warn] colcon build had errors — rebuild after editing /work or /opt/yumi_ws/src"

# Auto-source ROS + workspace and drop into /work if mounted. If the overlay
# never built (community packages drift, rosdep gap, etc.) the in-image colcon
# step warns instead of failing — surface that loudly on shell startup so the
# user does not silently get a "package not found" later.
RUN echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc \
 && echo "if [ -f ${YUMI_WS}/install/setup.bash ]; then" >> /root/.bashrc \
 && echo "  source ${YUMI_WS}/install/setup.bash" >> /root/.bashrc \
 && echo "else" >> /root/.bashrc \
 && echo "  echo \"[warn] ${YUMI_WS}/install/setup.bash missing — overlay not built.\"" >> /root/.bashrc \
 && echo "  echo \"        Rebuild with:  cd ${YUMI_WS} && colcon build --symlink-install --event-handlers console_direct+\"" >> /root/.bashrc \
 && echo "fi" >> /root/.bashrc \
 && echo "[ -d /work ] && cd /work" >> /root/.bashrc

WORKDIR ${YUMI_WS}
CMD ["/bin/bash"]

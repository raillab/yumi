# ----------------------------------------------------------------------------
# YuMI ROS 1 Environment (Ubuntu 16.04 + ROS Kinetic)
#
# Why kinetic and not noetic:
#   The canonical YuMi ROS package (kth-ros-pkg/yumi) targets kinetic and was
#   never ported to noetic / Python 3. Migrating requires forking and patching
#   that package. This Dockerfile stays on kinetic for compatibility but
#   addresses the issues that made the kinetic image stop building in 2025:
#     - the ROS apt GPG key rotation
#     - unpinned upstream branches
#     - missing X11 / workspace plumbing for RViz & MoveIt
# ----------------------------------------------------------------------------
FROM osrf/ros:kinetic-desktop-full

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    YUMI_WS=/opt/yumi_depends_ws \
    ROS_DISTRO=kinetic \
    PATH=/root/.local/bin:$PATH \
    QT_X11_NO_MITSHM=1

# ROS rotated apt signing keys in mid-2025; older base images ship the
# expired one and fail at apt-get update with NO_PUBKEY. Refresh it before
# anything else.
RUN apt-get update -o Acquire::AllowInsecureRepositories=true \
        -o Acquire::AllowDowngradeToInsecureRepositories=true \
        --allow-unauthenticated || true \
 && apt-get install -y --no-install-recommends --allow-unauthenticated \
        gnupg2 curl ca-certificates \
 && curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
        | apt-key add - \
 && rm -rf /var/lib/apt/lists/*

# ROS deps (control / MoveIt / Gazebo) plus X11 utilities for RViz forwarding.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    python-pip \
    protobuf-compiler \
    protobuf-c-compiler \
    mesa-utils \
    x11-apps \
    libgl1-mesa-glx \
    libgl1-mesa-dri \
    ros-${ROS_DISTRO}-control-toolbox \
    ros-${ROS_DISTRO}-controller-interface \
    ros-${ROS_DISTRO}-controller-manager \
    ros-${ROS_DISTRO}-effort-controllers \
    ros-${ROS_DISTRO}-force-torque-sensor-controller \
    ros-${ROS_DISTRO}-gazebo-ros-control \
    ros-${ROS_DISTRO}-joint-limits-interface \
    ros-${ROS_DISTRO}-joint-state-publisher \
    ros-${ROS_DISTRO}-joint-state-controller \
    ros-${ROS_DISTRO}-joint-trajectory-controller \
    ros-${ROS_DISTRO}-moveit \
    ros-${ROS_DISTRO}-moveit-commander \
    ros-${ROS_DISTRO}-moveit-core \
    ros-${ROS_DISTRO}-moveit-planners \
    ros-${ROS_DISTRO}-moveit-ros-move-group \
    ros-${ROS_DISTRO}-moveit-ros-planning \
    ros-${ROS_DISTRO}-moveit-ros-visualization \
    ros-${ROS_DISTRO}-moveit-simple-controller-manager \
    ros-${ROS_DISTRO}-position-controllers \
    ros-${ROS_DISTRO}-rqt-joint-trajectory-controller \
    ros-${ROS_DISTRO}-transmission-interface \
    ros-${ROS_DISTRO}-velocity-controllers \
    ros-${ROS_DISTRO}-rviz \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --user pyftpdlib \
 && pip install --no-cache-dir --user --upgrade pyassimp

# Initialize the catkin workspace.
RUN mkdir -p ${YUMI_WS}/src \
 && /bin/bash -lc "source /opt/ros/${ROS_DISTRO}/setup.bash && cd ${YUMI_WS}/src && catkin_init_workspace"

# Pin every upstream — refs accept either a branch or a commit SHA. Override
# at build time with --build-arg <NAME>=<sha> for reproducible builds.
ARG INDUSTRIAL_CORE_REPO=https://github.com/ros-industrial/industrial_core.git
ARG INDUSTRIAL_CORE_REF=kinetic-devel
ARG ABB_REPO=https://github.com/ros-industrial/abb.git
ARG ABB_REF=kinetic
ARG YUMI_REPO=https://github.com/kth-ros-pkg/yumi.git
ARG YUMI_REF=master
ARG HECTOR_MODELS_REF=indigo-devel
ARG OPTOFORCE_REF=master
ARG OPTOFORCE_ROS_REF=master
ARG ETHERDAQ_REF=master
ARG FT_TOOLS_REF=master

WORKDIR ${YUMI_WS}/src
RUN git clone ${INDUSTRIAL_CORE_REPO} \
 && cd industrial_core && git checkout ${INDUSTRIAL_CORE_REF} && cd .. \
 # idempotent C++11 patch — anchored to a stable line, not "line 4"
 && if ! grep -q "add_compile_options(-std=c++11)" industrial_core/industrial_trajectory_filters/CMakeLists.txt; then \
        sed -i '/^cmake_minimum_required/a add_compile_options(-std=c++11)' \
            industrial_core/industrial_trajectory_filters/CMakeLists.txt; \
    fi \
 && git clone ${ABB_REPO} && cd abb && git checkout ${ABB_REF} && cd .. \
 && rm -rf abb/abb_irb4400_support abb/abb_resources \
 && git clone ${YUMI_REPO} && cd yumi && git checkout ${YUMI_REF} && cd .. \
 && git clone https://github.com/tu-darmstadt-ros-pkg/hector_models.git \
 && cd hector_models && git checkout ${HECTOR_MODELS_REF} && cd .. \
 && git clone https://github.com/kth-ros-pkg/optoforce.git \
 && cd optoforce && git checkout ${OPTOFORCE_REF} && cd .. \
 && git clone https://github.com/kth-ros-pkg/optoforce_ros.git \
 && cd optoforce_ros && git checkout ${OPTOFORCE_ROS_REF} && cd .. \
 && git clone https://github.com/kth-ros-pkg/etherdaq_ros.git \
 && cd etherdaq_ros && git checkout ${ETHERDAQ_REF} && cd .. \
 && git clone https://github.com/kth-ros-pkg/force_torque_tools.git \
 && cd force_torque_tools && git checkout ${FT_TOOLS_REF}

# Build (Release).
WORKDIR ${YUMI_WS}
RUN /bin/bash -lc "source /opt/ros/${ROS_DISTRO}/setup.bash && catkin_make -DCMAKE_BUILD_TYPE=Release"

# Auto-source ROS + workspace + drop into /work if mounted.
RUN echo "export YUMI_WS='${YUMI_WS}'" >> /root/.bashrc \
 && echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc \
 && echo "source ${YUMI_WS}/devel/setup.bash" >> /root/.bashrc \
 && echo "[ -d /work ] && cd /work" >> /root/.bashrc

WORKDIR ${YUMI_WS}
CMD ["/bin/bash"]

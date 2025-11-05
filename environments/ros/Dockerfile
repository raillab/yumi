# ----------------------------------------------------------------------------
# YuMI ROS Environment (Ubuntu 16.04 + ROS Kinetic)
# Follows the provided setup: dependencies, workspace, clones, build.
# Note: Uses the official ROS base image for stability.
# ----------------------------------------------------------------------------
FROM ros:kinetic-ros-base

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    YUMI_WS=/opt/yumi_depends_ws \
    ROS_DISTRO=kinetic \
    PATH=/root/.local/bin:$PATH

# Core tools and dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    python-pip \
    protobuf-compiler \
    protobuf-c-compiler \
    # ROS control / MoveIt / Gazebo interfaces and controllers
    ros-$ROS_DISTRO-control-toolbox \
    ros-$ROS_DISTRO-controller-interface \
    ros-$ROS_DISTRO-controller-manager \
    ros-$ROS_DISTRO-effort-controllers \
    ros-$ROS_DISTRO-force-torque-sensor-controller \
    ros-$ROS_DISTRO-gazebo-ros-control \
    ros-$ROS_DISTRO-joint-limits-interface \
    ros-$ROS_DISTRO-joint-state-publisher \
    ros-$ROS_DISTRO-joint-state-controller \
    ros-$ROS_DISTRO-joint-trajectory-controller \
    ros-$ROS_DISTRO-moveit-commander \
    ros-$ROS_DISTRO-moveit-core \
    ros-$ROS_DISTRO-moveit-planners \
    ros-$ROS_DISTRO-moveit-ros-move-group \
    ros-$ROS_DISTRO-moveit-ros-planning \
    ros-$ROS_DISTRO-moveit-ros-visualization \
    ros-$ROS_DISTRO-moveit-simple-controller-manager \
    ros-$ROS_DISTRO-position-controllers \
    ros-$ROS_DISTRO-rqt-joint-trajectory-controller \
    ros-$ROS_DISTRO-transmission-interface \
    ros-$ROS_DISTRO-velocity-controllers \
    ros-$ROS_DISTRO-moveit \
    && rm -rf /var/lib/apt/lists/*

# Python user packages (match instructions)
RUN pip install --no-cache-dir --user pyftpdlib \
 && pip install --no-cache-dir --user --upgrade pyassimp

# Create YuMi ROS workspace and initialize
RUN mkdir -p ${YUMI_WS}/src \
 && /bin/bash -lc "source /opt/ros/$ROS_DISTRO/setup.bash && cd ${YUMI_WS}/src && catkin_init_workspace" \
 && /bin/bash -lc "source /opt/ros/$ROS_DISTRO/setup.bash && cd ${YUMI_WS} && catkin_make"

# Environment for new shells
RUN echo "export YUMI_WS='${YUMI_WS}'" >> /root/.bashrc \
 && echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc \
 && echo "source ${YUMI_WS}/devel/setup.bash" >> /root/.bashrc

# Clone required repositories
WORKDIR ${YUMI_WS}/src
RUN git clone https://github.com/OrebroUniversity/industrial_core.git \
 && sed -i '4i add_compile_options(-std=c++11)' industrial_core/industrial_trajectory_filters/CMakeLists.txt \
 && git clone https://github.com/ros-industrial/abb.git \
 && rm -rf abb/abb_irb4400_support abb/abb_resources \
 && git clone https://github.com/kth-ros-pkg/yumi.git \
 && git clone https://github.com/tu-darmstadt-ros-pkg/hector_models.git \
 && git clone https://github.com/kth-ros-pkg/optoforce.git \
 && git clone https://github.com/kth-ros-pkg/optoforce_ros.git \
 && git clone https://github.com/kth-ros-pkg/etherdaq_ros.git \
 && git clone https://github.com/kth-ros-pkg/force_torque_tools.git

# Build everything Release
WORKDIR ${YUMI_WS}
RUN /bin/bash -lc "source /opt/ros/$ROS_DISTRO/setup.bash && catkin_make -DCMAKE_BUILD_TYPE=Release"

# Recent changes workflow (manual):
# If you need to refresh yumi package later (WARNING: deletes local changes):
#   cd $YUMI_WS
#   rm -rf build/ devel/
#   cd src && rm -rf yumi && git clone https://github.com/kth-ros-pkg/yumi.git
#   cd yumi && git checkout origin/<branch_name>
#   cd $YUMI_WS && catkin_make -DCMAKE_BUILD_TYPE=Release

# Default workdir
WORKDIR ${YUMI_WS}

# Convenience shell
CMD ["/bin/bash"]
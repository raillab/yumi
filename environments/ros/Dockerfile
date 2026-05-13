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

# pyftpdlib 1.5.7+ and pyassimp 5.x are Python-3-only and ship pyproject.toml
# without a setup.py, which pip 8.1.1 (the version on Kinetic / Py2.7) cannot
# parse. Pin to the last releases that still expose setup.py for Py2.
RUN pip install --no-cache-dir --user \
        'pyftpdlib<1.5.7' \
        'pyassimp<5'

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
# kth-ros-pkg/yumi has no `master` branch — the maintainer's default is
# `egm_modifications`, the most recent and most complete branch (yumi_*
# packages at 0.0.4). Other available branches: `melodic`, `feature/egm`,
# `optodaq_sensors`, `project/FACT`.
ARG YUMI_REF=egm_modifications
ARG HECTOR_MODELS_REF=indigo-devel
ARG OPTOFORCE_REF=master
ARG OPTOFORCE_ROS_REF=master
ARG ETHERDAQ_REF=master
ARG FT_TOOLS_REF=master

WORKDIR ${YUMI_WS}/src

# Each upstream is cloned in its own RUN so a failure surfaces the exact repo
# instead of a generic "exit 1" from a fused block. GitHub renamed many
# default branches from `master` to `main` in 2020-2021; checkout falls back
# to `main` when the pinned ref is missing.

# --- Required: industrial_core + idempotent C++11 patch -------------------
RUN echo "[clone] industrial_core (${INDUSTRIAL_CORE_REF})" \
 && git clone "${INDUSTRIAL_CORE_REPO}" industrial_core \
 && (cd industrial_core && (git checkout "${INDUSTRIAL_CORE_REF}" || git checkout master || git checkout main \
        || { echo "[ERROR] industrial_core: no usable branch — available:"; git branch -a; exit 1; })) \
 && if ! grep -q "add_compile_options(-std=c++11)" industrial_core/industrial_trajectory_filters/CMakeLists.txt; then \
        sed -i '/^cmake_minimum_required/a add_compile_options(-std=c++11)' \
            industrial_core/industrial_trajectory_filters/CMakeLists.txt; \
    fi

# --- Required: abb driver (drop unused IRB models) ------------------------
RUN echo "[clone] abb (${ABB_REF})" \
 && git clone "${ABB_REPO}" abb \
 && (cd abb && (git checkout "${ABB_REF}" || git checkout master || git checkout main \
        || { echo "[ERROR] abb: no usable branch — available:"; git branch -a; exit 1; })) \
 && rm -rf abb/abb_irb4400_support abb/abb_resources

# --- Required: yumi (kth-ros-pkg) ----------------------------------------
# The KTH yumi repo has no master/main — default is egm_modifications. We
# still try master/main first as a fallback for forks that re-normalised.
RUN echo "[clone] yumi (${YUMI_REF})" \
 && git clone "${YUMI_REPO}" yumi \
 && (cd yumi && (git checkout "${YUMI_REF}" || git checkout master || git checkout main || git checkout egm_modifications \
        || { echo "[ERROR] yumi: no usable branch — available:"; git branch -a; exit 1; }))

# --- Required: hector_models (gripper / sensor URDFs used by yumi) -------
RUN echo "[clone] hector_models (${HECTOR_MODELS_REF})" \
 && git clone https://github.com/tu-darmstadt-ros-pkg/hector_models.git \
 && (cd hector_models && (git checkout "${HECTOR_MODELS_REF}" || git checkout master || git checkout main \
        || { echo "[ERROR] hector_models: no usable branch — available:"; git branch -a; exit 1; }))

# --- Optional: F/T sensor stacks (kth-ros-pkg) ----------------------------
# Several of these repos are dormant / renamed / private. They are only
# useful with the matching hardware, so we log and continue rather than
# block the whole image on them. catkin_make below skips packages that did
# not land in src/, so a missing optional repo costs you nothing unless you
# actually have the sensor.
RUN set +e; \
    for entry in \
        "https://github.com/kth-ros-pkg/optoforce.git|${OPTOFORCE_REF}" \
        "https://github.com/kth-ros-pkg/optoforce_ros.git|${OPTOFORCE_ROS_REF}" \
        "https://github.com/kth-ros-pkg/etherdaq_ros.git|${ETHERDAQ_REF}" \
        "https://github.com/kth-ros-pkg/force_torque_tools.git|${FT_TOOLS_REF}" \
    ; do \
        repo="${entry%|*}"; \
        ref="${entry#*|}"; \
        dir="$(basename "$repo" .git)"; \
        echo "[clone-optional] $dir ($ref)"; \
        if git clone "$repo" "$dir"; then \
            (cd "$dir" && (git checkout "$ref" || git checkout master || git checkout main)) \
                || echo "  [warn] $dir: checkout '$ref' (and master/main) failed — leaving on the clone's default branch"; \
        else \
            echo "  [warn] $dir: clone of $repo failed — skipping"; \
            rm -rf "$dir"; \
        fi; \
    done; \
    true

# Build (Release).
WORKDIR ${YUMI_WS}
RUN /bin/bash -lc "source /opt/ros/${ROS_DISTRO}/setup.bash && catkin_make -DCMAKE_BUILD_TYPE=Release"

# Helper script: FTP-upload the kth-ros-pkg/yumi RAPID modules onto the
# controller. Mirrors the python_sdk install_yumi_servers helper, but for
# the kth driver's modules (RWS + Grippers profiles).
COPY scripts/install_yumi_kth_servers.py /usr/local/bin/install_yumi_kth_servers
RUN chmod +x /usr/local/bin/install_yumi_kth_servers

# Auto-source ROS + workspace + drop into /work if mounted.
RUN echo "export YUMI_WS='${YUMI_WS}'" >> /root/.bashrc \
 && echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc \
 && echo "source ${YUMI_WS}/devel/setup.bash" >> /root/.bashrc \
 && echo "[ -d /work ] && cd /work" >> /root/.bashrc

WORKDIR ${YUMI_WS}
CMD ["/bin/bash"]

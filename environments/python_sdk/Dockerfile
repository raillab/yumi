# ----------------------------------------------------------------------------
# YuMI dev container (Python 2.7) with yumipy (galou/robotware6_06)
# No ROS required. Intended for direct Ethernet link to ABB YuMI XP23 port.
#
# Why python:2.7-slim-buster instead of Miniconda2:
#   Python 2 reached EOL in Jan 2020. Anaconda's "Miniconda2-latest-" link is
#   unreliable and conda's default channels have stopped indexing Py2 packages.
#   The official python:2.7-slim-buster image, by contrast, is frozen on Docker
#   Hub, ships with pip, and pulls reproducibly. Plain pip against PyPI is the
#   most stable Py2 package management path remaining.
# ----------------------------------------------------------------------------

FROM python:2.7.18-slim-buster

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

# Buster left the main mirrors in 2024 and security.debian.org no longer
# serves it either. Point apt at archive.debian.org for buster main and drop
# the security/updates suites entirely — this is a dev container for a
# frozen toolchain, not a production host.
RUN printf 'deb http://archive.debian.org/debian buster main\n' > /etc/apt/sources.list \
 && echo 'Acquire::Check-Valid-Until "false";' > /etc/apt/apt.conf.d/99no-check-valid \
 && apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    build-essential \
    git \
    curl \
    wget \
    libusb-1.0-0 \
    libusb-1.0-0-dev \
    libssl-dev \
    libgl1 \
    libgtk2.0-0 \
    pkg-config \
    tmux \
    nano \
    iputils-ping \
    net-tools \
    iproute2 \
    netcat-openbsd \
    tcpdump \
    traceroute \
    ftp \
 && rm -rf /var/lib/apt/lists/*

# Pinned Py2-compatible scientific stack. Plain pip from PyPI — no conda.
RUN pip install --upgrade "pip<21" "setuptools<45" \
 && pip install \
      numpy==1.16.6 \
      scipy==1.2.3 \
      cython==0.29.36 \
      pyyaml==5.4.1 \
      pyusb==1.0.2 \
      ipython==5.10.0 \
      opencv-python==4.2.0.32

# Pre-pin Py2-compatible versions of yumipy's transitive deps. Several of
# these libraries dropped Py2 support without declaring Requires-Python
# metadata, so a naive resolver picks Py3-only releases (with f-strings)
# and fails at compile time. Pre-installing the right version short-circuits
# the resolver.
RUN pip install \
      "setproctitle<1.2" \
      "multiprocess<0.71" \
      "dill<0.4" \
      "joblib<1.0" \
      "future<1.0" \
      "six<2.0" \
      "matplotlib<3.0" \
      "Pillow<7.0" \
      "pandas<0.25" \
      "scikit-learn<0.21" \
      "scikit-image<0.15" \
      "tornado<6.0" \
      "ruamel.yaml<0.17" \
      "rospkg<1.5" \
      "catkin_pkg<0.6" \
      "autolab_core<1.0" \
      "colorlog<5"

# Flask 1.1.x is the last release line with Py2 support. Pin its transitive
# deps explicitly — Werkzeug 2.x, Jinja2 3.x, MarkupSafe 2.x, click 8.x and
# itsdangerous 2.x all dropped Py2 without setting Requires-Python, so the
# resolver picks Py3-only releases by default.
RUN pip install \
      "Flask==1.1.4" \
      "Werkzeug==1.0.1" \
      "Jinja2==2.11.3" \
      "MarkupSafe==1.1.1" \
      "itsdangerous==1.1.0" \
      "click==7.1.2"

# yumipy (galou fork, RobotWare 6.06).
# YUMIPY_REF accepts a branch name OR a commit SHA — override with
#   docker build --build-arg YUMIPY_REF=<sha> .
# to lock a reproducible image.
#
# Use `pip install .` (not `setup.py install`) so the resolver respects
# Requires-Python metadata for any deps still left to fetch.
ARG YUMIPY_REF=robotware6_06
WORKDIR /opt
RUN git clone https://github.com/galou/yumipy.git \
 && cd yumipy \
 && git checkout ${YUMIPY_REF} \
 && pip install .

# Workspace
RUN mkdir -p /work
WORKDIR /work

# Helper script: push SERVER_LEFT.mod / SERVER_RIGHT.mod onto the controller.
COPY scripts/install_yumi_servers.py /usr/local/bin/install_yumi_servers
RUN chmod +x /usr/local/bin/install_yumi_servers


# Smoke-test imports on startup so a broken image fails loudly.
CMD ["bash", "-lc", "python -V && python -c 'import yumipy; print(\"yumipy OK\")' && echo 'Ready. Run `install_yumi_servers --help` to push SERVER_*.mod onto the controller. Your code is in /work' && bash"]

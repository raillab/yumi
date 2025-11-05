# ----------------------------------------------------------------------------
# YuMI dev container (Python 2.7) with yumipy (galou/robotware6_06)
# No ROS required. Intended for direct Ethernet link to ABB YuMI XP23 port.
# ----------------------------------------------------------------------------

FROM ubuntu:20.04

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    PATH=/opt/conda/bin:$PATH

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    build-essential \
    git \
    curl \
    wget \
    libusb-1.0-0 \
    libusb-1.0-0-dev \
    libssl1.1 \
    libgl1 \
    libgtk2.0-0 \
    pkg-config \
    tmux \
    nano \
 && rm -rf /var/lib/apt/lists/*

# Install Miniconda2 (Python 2)
RUN wget -q https://repo.anaconda.com/miniconda/Miniconda2-latest-Linux-x86_64.sh -O /tmp/miniconda.sh \
 && bash /tmp/miniconda.sh -b -p /opt/conda \
 && rm -f /tmp/miniconda.sh \
 && conda config --set always_yes yes --set changeps1 no \
 && conda update -q conda

# Py2 env + pinned deps
RUN conda create -n py27 python=2.7 \
 && /opt/conda/envs/py27/bin/pip install \
      numpy==1.16.6 \
      scipy==1.2.3 \
      cython==0.29.36 \
      pyyaml==5.4.1 \
      pyusb==1.0.2 \
      ipython==5.10.0 \
      opencv-python==4.2.0.32 \
 && ln -s /opt/conda/envs/py27/bin/python /usr/local/bin/python \
 && ln -s /opt/conda/envs/py27/bin/pip /usr/local/bin/pip

# yumipy (galou fork, RobotWare 6.06)
WORKDIR /opt
RUN git clone -b robotware6_06 --single-branch https://github.com/galou/yumipy.git \
 && cd yumipy \
 && /opt/conda/envs/py27/bin/python setup.py install

# Workspace
RUN mkdir -p /work
WORKDIR /work

CMD ["bash", "-lc", "python -V && echo 'Ready. Your code is in /work' && bash"]
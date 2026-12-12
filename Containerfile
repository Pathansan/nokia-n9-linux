FROM debian:bookworm

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    wget \
    git \
    xz-utils \
    build-essential \
    bc \
    bison \
    flex \
    libssl-dev \
    libelf-dev \
    lzop \
    u-boot-tools \
    device-tree-compiler \
    cpio \
    kmod \
    gcc-arm-linux-gnueabihf \
    debootstrap \
    qemu-user-static \
    e2fsprogs \
    dosfstools \
    rsync \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /work

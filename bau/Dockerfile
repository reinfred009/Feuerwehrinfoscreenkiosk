# Bauumgebung: Debian 13, dieselbe Version wie im Image
FROM debian:trixie
ENV DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      mmdebstrap squashfs-tools dosfstools mtools e2fsprogs fdisk \
      grub-common grub-pc-bin grub-efi-amd64-bin busybox-static kmod cpio \
      lz4 zstd xz-utils console-setup xkb-data zip unzip ca-certificates curl \
      python3 gcc libc6-dev openssh-client procps file \
 && apt-get install -y qemu-system-x86 ovmf \
 && rm -rf /var/lib/apt/lists/*

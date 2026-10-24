#!/bin/bash
set -e

BUILDER_UID="$(id -u)"
BUILDER_GID="$(id -g)"
CACHE_DIR="buildroot.build"

if [ "$BUILDER_UID" -eq "0" ] || [ "$BUILDER_GID" == "0" ]; then
  echo "ERROR: Please run this script as a regular (non-root) user with sudo privileges."
  exit 1
fi

mkdir -p "${CACHE_DIR}"
docker build -t ovos:local .

if [ ! -f buildroot/Makefile ]; then
  # Initialize git submodule
  git submodule update --init
fi

if command -v losetup >/dev/null && [ ! -e /dev/loop0 ]; then
  # Make sure loop devices are present before starting the container
  sudo losetup -f > /dev/null
fi

# Make sure ARM64 binaries can be executed transparently on the x86_64
# Docker host. mkosi uses this when building the ARM64 target image.
if [ ! -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ]; then
  echo "ARM64 binfmt_misc handler is not registered."
  echo "Registering qemu-aarch64..."

  docker run --privileged --rm \
    tonistiigi/binfmt \
    --install arm64
fi

# Verify that the registration is available before starting the build
# container.
if [ ! -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ]; then
  echo "ERROR: ARM64 qemu-aarch64 binfmt_misc registration failed."
  exit 1
fi

docker run -it --rm --privileged \
  -v "$(pwd):/build" -v "${CACHE_DIR}:/cache" \
  -e BUILDER_UID="${BUILDER_UID}" -e BUILDER_GID="${BUILDER_GID}" \
  ovos:local "${@:-bash}"

#!/bin/bash

set -euo pipefail

###############################################################################
# Buildroot post-image script
#
# OpenVoiceOS image generation
#
# Buildroot produces:
#   - rootfs.tar
#   - Image
#   - UEFI DTBs
#
# mkosi consumes the finalized Buildroot rootfs and becomes the systemd
# image-generation layer.
###############################################################################

###############################################################################
# Buildroot arguments
#
# Buildroot always passes BINARIES_DIR as $1.
#
# Our second argument is expected to be the board directory, supplied through
# BR2_ROOTFS_POST_IMAGE_SCRIPT_ARGS.
###############################################################################

BINARIES_DIR="${1:?Missing Buildroot BINARIES_DIR argument}"
BOARD_DIR="${2:?Missing board directory argument}"

BOARD_TYPE="$(basename "${BOARD_DIR}")"

###############################################################################
# Buildroot-provided environment
###############################################################################

: "${HOST_DIR:?HOST_DIR is not set}"
: "${BASE_DIR:?BASE_DIR is not set}"

###############################################################################
# OpenVoiceOS / mkosi paths
###############################################################################

MKOSI="${HOST_DIR}/bin/mkosi"

# The mkosi project lives at the top level of the build workspace.
#
# BASE_DIR is the Buildroot output base directory (e.g. /build/buildroot.output),
# so the OpenVoiceOS/mkosi project itself is the parent directory in our
# current build layout.
#
# This is intentionally derived rather than hard-coded to /build.
PROJECT_DIR="$(dirname "${BASE_DIR}")"

MKOSI_CONF="${PROJECT_DIR}/mkosi.conf"
MKOSI_DROPIN_DIR="${PROJECT_DIR}/mkosi.conf.d"
MKOSI_EXTRA_DIR="${PROJECT_DIR}/mkosi.extra"
MKOSI_REPART_DIR="${PROJECT_DIR}/mkosi.repart"
MKOSI_FINALIZE="${PROJECT_DIR}/mkosi.finalize"

###############################################################################
# Buildroot artifacts
###############################################################################

ROOTFS_TAR="${BINARIES_DIR}/rootfs.tar"
KERNEL_BUILD_IMAGE="${BASE_DIR}/build/linux-custom/arch/arm64/boot/Image"
KERNEL_IMAGE="${BINARIES_DIR}/Image"

# RPi4 DTB produced by the Buildroot Linux package.
DTB="${BASE_DIR}/build/linux-custom/arch/arm64/boot/dts/broadcom/bcm2711-rpi-4-b.dtb"

###############################################################################
# Output
#
# Keep mkosi's generated artifacts together with the Buildroot image
# artifacts for this first integration test.
###############################################################################

MKOSI_OUTPUT_DIR="${PROJECT_DIR}/mkosi.output"

###############################################################################
# Helper functions
###############################################################################

error() {
    echo
    echo "ERROR: $*" >&2
    echo
    exit 1
}

info() {
    echo
    echo ">>> $*"
}

###############################################################################
# Stage ARM64 EFI-stub kernel
###############################################################################

info "Staging ARM64 EFI-stub kernel image"

[ -f "${KERNEL_BUILD_IMAGE}" ] \
    || error "ARM64 kernel Image not found: ${KERNEL_BUILD_IMAGE}"

install -m 0644 \
    "${KERNEL_BUILD_IMAGE}" \
    "${KERNEL_IMAGE}"

info "Kernel image staged at: ${KERNEL_IMAGE}"

###############################################################################
# Validate environment
###############################################################################

info "Validating OpenVoiceOS mkosi build environment"

[ -x "${MKOSI}" ] \
    || error "Buildroot host mkosi not found: ${MKOSI}"

[ -f "${MKOSI_CONF}" ] \
    || error "mkosi.conf not found: ${MKOSI_CONF}"

[ -d "${MKOSI_DROPIN_DIR}" ] \
    || error "mkosi.conf.d directory not found: ${MKOSI_DROPIN_DIR}"

[ -f "${ROOTFS_TAR}" ] \
    || error "Buildroot rootfs archive not found: ${ROOTFS_TAR}"

[ -f "${KERNEL_IMAGE}" ] \
    || error "Buildroot kernel image not found: ${KERNEL_IMAGE}"

[ -f "${DTB}" ] \
    || error "Buildroot RPi4 DTB not found: ${DTB}"

###############################################################################
# Determine kernel version from the FINAL Buildroot rootfs artifact.
#
# Do not use TARGET_DIR here.
#
# The rootfs archive is the finalized Buildroot root filesystem artifact and
# therefore the authoritative source for the installed kernel module tree.
###############################################################################

info "Determining kernel version from finalized Buildroot rootfs"

KERNEL_VERSION="$(
    tar -tf "${ROOTFS_TAR}" \
        | sed -n \
            's#^\./usr/lib/modules/\([^/][^/]*\)/$#\1#p' \
        | head -n 1
)"

[ -n "${KERNEL_VERSION}" ] \
    || error "Could not determine kernel version from ${ROOTFS_TAR}"

info "Detected kernel version: ${KERNEL_VERSION}"

###############################################################################
# Verify that the matching kernel module tree exists in the FINAL rootfs
# archive.
###############################################################################

if ! tar -tf "${ROOTFS_TAR}" \
        "./usr/lib/modules/${KERNEL_VERSION}/modules.dep" \
        >/dev/null 2>&1; then
    error \
        "Kernel module metadata not found in finalized rootfs: " \
        "/usr/lib/modules/${KERNEL_VERSION}/modules.dep"
fi

###############################################################################
# Stage the Buildroot kernel and its complete module tree for mkosi.
#
# Buildroot produces the kernel image separately from rootfs.tar. The module
# tree, however, is part of the finalized rootfs and must be made available
# to mkosi together with the kernel.
#
# mkosi uses the kernel/module tree when constructing the UKI and its initrd.
# Therefore do not create a synthetic module directory containing only
# vmlinux. Stage the complete Buildroot module tree.
###############################################################################

info "Staging Buildroot kernel and module tree for mkosi"

MKOSI_KERNEL_DIR="${BINARIES_DIR}/mkosi.kernel"
MKOSI_KERNEL_MODULE_DIR="${MKOSI_KERNEL_DIR}/usr/lib/modules/${KERNEL_VERSION}"

rm -rf "${MKOSI_KERNEL_DIR}"
mkdir -p "${MKOSI_KERNEL_MODULE_DIR}"

[ -f "${KERNEL_IMAGE}" ] \
    || error "Buildroot kernel image not found: ${KERNEL_IMAGE}"

info "Extracting Buildroot kernel module tree"

tar -xf "${ROOTFS_TAR}" \
    -C "${MKOSI_KERNEL_DIR}" \
    "./usr/lib/modules/${KERNEL_VERSION}"

info "Staging Buildroot kernel image"

install -m 0644 \
    "${KERNEL_IMAGE}" \
    "${MKOSI_KERNEL_MODULE_DIR}/vmlinuz"

info "Staging Raspberry Pi Device Trees"

MKOSI_DTB_DIR="${MKOSI_KERNEL_MODULE_DIR}/dtb/broadcom"
mkdir -p "${MKOSI_DTB_DIR}"

for dtb in "${BASE_DIR}/build/linux-custom/arch/arm64/boot/dts/broadcom/"bcm2711*.dtb; do
    install -m 0644 "${dtb}" "${MKOSI_DTB_DIR}/"
done

info "Staged DTB: /usr/lib/modules/${KERNEL_VERSION}/dtb/broadcom/bcm2711-rpi-4-b.dtb"
info "Staged kernel: /usr/lib/modules/${KERNEL_VERSION}/vmlinuz"
info "Staged modules: /usr/lib/modules/${KERNEL_VERSION}"

###############################################################################
# Display build inputs
###############################################################################

info "OpenVoiceOS mkosi build inputs"

echo "  Project directory : ${PROJECT_DIR}"
echo "  mkosi             : ${MKOSI}"
echo "  mkosi.conf        : ${MKOSI_CONF}"
echo "  Board directory   : ${BOARD_DIR}"
echo "  Board type        : ${BOARD_TYPE}"
echo "  Rootfs            : ${ROOTFS_TAR}"
echo "  Kernel            : ${KERNEL_IMAGE}"
echo "  DTB               : ${DTB}"
echo "  Kernel version    : ${KERNEL_VERSION}"
echo "  mkosi output      : ${MKOSI_OUTPUT_DIR}"

###############################################################################
# Clean only the previous mkosi test output.
#
# Do NOT clean the Buildroot images directory itself.
###############################################################################

rm -rf "${MKOSI_OUTPUT_DIR}"
mkdir -p "${MKOSI_OUTPUT_DIR}"

###############################################################################
# Build with mkosi
#
# Important:
#
#   --directory "${PROJECT_DIR}"
#
# makes the top-level OpenVoiceOS directory the mkosi project directory.
#
# Therefore mkosi discovers:
#
#   ${PROJECT_DIR}/mkosi.conf
#   ${PROJECT_DIR}/mkosi.conf.d/
#   ${PROJECT_DIR}/mkosi.extra/
#   ${PROJECT_DIR}/mkosi.repart/
#   ${PROJECT_DIR}/mkosi.finalize
#
# We explicitly use the Buildroot host PATH so all systemd/mkosi helper
# binaries installed by Buildroot are preferred.
###############################################################################

info "Running mkosi"
export SYSTEMD_REPART_MKFS_OPTIONS_VFAT="-S 512"

"${MKOSI}" \
    --debug \
    --debug-workspace \
    --directory="${PROJECT_DIR}"

###############################################################################
# Finished
###############################################################################

info "mkosi image generation completed"

echo "Generated artifacts:"
find "${MKOSI_OUTPUT_DIR}" \
    -maxdepth 2 \
    -type f \
    -printf '  %p\n' \
    | sort

exit 0

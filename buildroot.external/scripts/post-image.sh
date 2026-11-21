#!/bin/bash

set -euo pipefail

###############################################################################
# Buildroot post-image script
#
# OpenVoiceOS Layer 1 kernel and module staging
#
# Buildroot produces the finalized rootfs.tar and the kernel build artifacts.
# This script stages the ARM64 kernel, its complete matching module tree, and
# the Raspberry Pi 4 Device Tree files for the subsequent mkosi build.
#
# Image creation is deliberately handled outside Buildroot by the Makefile
# orchestration and mkosi. This script must not invoke mkosi or modify
# mkosi.output.
###############################################################################

###############################################################################
# Buildroot arguments
#
# Buildroot passes BINARIES_DIR as $1, followed by
# BR2_ROOTFS_POST_SCRIPT_ARGS and BR2_ROOTFS_POST_IMAGE_SCRIPT_ARGS.
# The current rpi4_defconfig supplies the board directory as the first
# post-script argument.
###############################################################################

BINARIES_DIR="${1:?Missing Buildroot BINARIES_DIR argument}"
BOARD_DIR="${2:?Missing board directory argument}"
BOARD_TYPE="$(basename "${BOARD_DIR}")"

###############################################################################
# Buildroot-provided environment
###############################################################################

: "${BASE_DIR:?BASE_DIR is not set}"

###############################################################################
# Buildroot artifacts
###############################################################################

ROOTFS_TAR="${BINARIES_DIR}/rootfs.tar"
KERNEL_BUILD_DIR="${BASE_DIR}/build/linux-custom/arch/arm64/boot"
KERNEL_BUILD_IMAGE="${KERNEL_BUILD_DIR}/Image"
KERNEL_IMAGE="${BINARIES_DIR}/Image"
DTB_SOURCE_DIR="${KERNEL_BUILD_DIR}/dts/broadcom"
RPi4_DTB="${DTB_SOURCE_DIR}/bcm2711-rpi-4-b.dtb"

###############################################################################
# mkosi kernel staging
###############################################################################

MKOSI_KERNEL_DIR="${BINARIES_DIR}/mkosi.kernel"

###############################################################################
# Helper functions
###############################################################################

error() {
    printf '\nERROR: %s\n\n' "$*" >&2
    exit 1
}

info() {
    printf '\n>>> %s\n' "$*"
}

###############################################################################
# Validate the Buildroot output and input paths
###############################################################################

info "Validating finalized Buildroot artifacts"

[ -d "${BOARD_DIR}" ] \
    || error "Buildroot board directory not found: ${BOARD_DIR}"

[ -f "${ROOTFS_TAR}" ] \
    || error "Buildroot rootfs archive not found: ${ROOTFS_TAR}"

[ -f "${KERNEL_BUILD_IMAGE}" ] \
    || error "ARM64 kernel Image not found: ${KERNEL_BUILD_IMAGE}"

[ -f "${RPi4_DTB}" ] \
    || error "Buildroot Raspberry Pi 4 DTB not found: ${RPi4_DTB}"

###############################################################################
# Determine the kernel module directory from the finalized rootfs archive.
#
# Do not inspect TARGET_DIR here. Buildroot may remove or recreate it while
# generating the final filesystem image. rootfs.tar is the authoritative
# artifact for the module tree that will be shipped in the Runtime/Host image.
#
# Also verify modules.dep while reading the archive listing. The awk process
# consumes the complete listing, avoiding an early-exit pipe with tar.
###############################################################################

info "Determining the kernel version from finalized rootfs.tar"

if ! MODULES_ARCHIVE_DIR="$(
    tar -tf "${ROOTFS_TAR}" | awk '
        {
            entry = $0

            if (module_dir == "" && entry ~ /^(\.\/)?usr\/lib\/modules\/[^/]+\/?$/) {
                module_dir = entry
                sub(/\/$/, "", module_dir)
            }

            if (module_dir != "" && entry == module_dir "/modules.dep") {
                has_modules_dep = 1
            }
        }
        END {
            if (module_dir == "" || !has_modules_dep) {
                exit 1
            }
            print module_dir
        }
    '
)"; then
    error "Could not find a complete /usr/lib/modules/<kernel-version> tree with modules.dep in ${ROOTFS_TAR}"
fi

# Tar archives may prefix entries with ./; normalize the extracted path while
# retaining the exact archive member path for the extraction command above.
MODULES_RELATIVE_DIR="${MODULES_ARCHIVE_DIR#./}"
KERNEL_VERSION="${MODULES_RELATIVE_DIR##*/}"

[ -n "${KERNEL_VERSION}" ] \
    || error "Could not determine kernel version from ${MODULES_ARCHIVE_DIR}"

info "Detected kernel version: ${KERNEL_VERSION}"

###############################################################################
# Stage the complete Buildroot kernel module tree for mkosi.
#
# mkosi needs the kernel image and its matching module tree when creating the
# UKI and initrd. Keep the complete modules directory from the finalized
# rootfs.tar; do not synthesize a reduced directory.
#
# mkosi.kernel is a generated staging directory owned by this script. Only
# this specific directory is replaced; Buildroot outputs and mkosi.output are
# left untouched.
###############################################################################

info "Staging Buildroot kernel and complete module tree"

rm -rf -- "${MKOSI_KERNEL_DIR}"
mkdir -p "${MKOSI_KERNEL_DIR}"

tar -xf "${ROOTFS_TAR}" \
    -C "${MKOSI_KERNEL_DIR}" \
    "${MODULES_ARCHIVE_DIR}"

MKOSI_KERNEL_MODULE_DIR="${MKOSI_KERNEL_DIR}/${MODULES_RELATIVE_DIR}"

[ -f "${MKOSI_KERNEL_MODULE_DIR}/modules.dep" ] \
    || error "Extracted kernel module metadata is missing: ${MKOSI_KERNEL_MODULE_DIR}/modules.dep"

install -m 0644 \
    "${KERNEL_BUILD_IMAGE}" \
    "${MKOSI_KERNEL_MODULE_DIR}/vmlinuz"

# Also publish the kernel Image in BINARIES_DIR for inspection and other
# build steps that consume the conventional Buildroot artifact path.
install -m 0644 \
    "${KERNEL_BUILD_IMAGE}" \
    "${KERNEL_IMAGE}"

###############################################################################
# Stage Raspberry Pi 4 Device Trees.
#
# The mkosi Host disk configuration selects broadcom/*.dtb from this staged
# directory. Copy the BCM2711 DTBs produced by this kernel build.
###############################################################################

info "Staging Raspberry Pi Device Trees"

MKOSI_DTB_DIR="${MKOSI_KERNEL_MODULE_DIR}/dtb/broadcom"
mkdir -p "${MKOSI_DTB_DIR}"

shopt -s nullglob
DTB_FILES=("${DTB_SOURCE_DIR}"/bcm2711*.dtb)
shopt -u nullglob

[ "${#DTB_FILES[@]}" -gt 0 ] \
    || error "No BCM2711 Device Tree files found in ${DTB_SOURCE_DIR}"

for dtb in "${DTB_FILES[@]}"; do
    install -m 0644 "${dtb}" "${MKOSI_DTB_DIR}/"
done

[ -f "${MKOSI_DTB_DIR}/bcm2711-rpi-4-b.dtb" ] \
    || error "The Raspberry Pi 4 Device Tree was not staged correctly"

###############################################################################
# Report staged inputs
###############################################################################

info "OpenVoiceOS kernel inputs staged for mkosi"

printf '  Buildroot base dir : %s\n' "${BASE_DIR}"
printf '  Binaries dir       : %s\n' "${BINARIES_DIR}"
printf '  Board directory    : %s\n' "${BOARD_DIR}"
printf '  Board type         : %s\n' "${BOARD_TYPE}"
printf '  Rootfs archive     : %s\n' "${ROOTFS_TAR}"
printf '  Kernel image       : %s\n' "${KERNEL_IMAGE}"
printf '  Kernel version     : %s\n' "${KERNEL_VERSION}"
printf '  Kernel staging     : %s\n' "${MKOSI_KERNEL_MODULE_DIR}"
printf '  Device Trees       : %s (%s files)\n' "${MKOSI_DTB_DIR}" "${#DTB_FILES[@]}"

info "Buildroot post-image staging completed"
printf '  mkosi input tree: %s\n' "${MKOSI_KERNEL_DIR}"
printf '  Next step: invoke mkosi from the top-level Makefile orchestration.\n'

exit 0

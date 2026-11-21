#!/bin/sh

set -eu

error() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

info() {
    printf '>>> %s\n' "$*"
}

# Buildroot passes TARGET_DIR followed by the Runtime-specific arguments.
if [ "$#" -ne 3 ]; then
    error "Usage: $0 <target-dir> <architecture> <sysext-level>"
fi

TARGET_DIR="$1"
RUNTIME_ARCHITECTURE="$2"
RUNTIME_SYSEXT_LEVEL="$3"

[ -d "${TARGET_DIR}" ] \
    || error "Target directory does not exist: ${TARGET_DIR}"

# Validate systemd architecture identifiers.
case "${RUNTIME_ARCHITECTURE}" in
    arm64|x86-64)
        ;;
    *)
        error "Unsupported Runtime architecture: ${RUNTIME_ARCHITECTURE}"
        ;;
esac

# Validate the systemd SYSEXT_LEVEL character set.
case "${RUNTIME_SYSEXT_LEVEL}" in
    ''|*[!a-z0-9._-]*)
        error "Invalid Runtime SYSEXT_LEVEL: ${RUNTIME_SYSEXT_LEVEL}"
        ;;
esac

# Resolve the br2-external root from this script's own location.
SCRIPT_DIR="$(CDPATH= cd "$(dirname "$0")" && pwd)"
BR2_EXTERNAL_DIR="$(CDPATH= cd "${SCRIPT_DIR}/.." && pwd)"
META_FILE="${BR2_EXTERNAL_DIR}/meta"

[ -r "${META_FILE}" ] \
    || error "OVOS metadata file not found: ${META_FILE}"

. "${META_FILE}"

: "${VERSION_MAJOR:?Missing VERSION_MAJOR}"
: "${VERSION_MINOR:?Missing VERSION_MINOR}"
: "${VERSION_BUILD:?Missing VERSION_BUILD}"
: "${OVOS_NAME:?Missing OVOS_NAME}"
: "${OVOS_ID:?Missing OVOS_ID}"
: "${DEPLOYMENT:?Missing DEPLOYMENT}"

# Validate values used in os-release.
case "${OVOS_ID}" in
    ''|*[!a-z0-9._-]*)
        error "Invalid OVOS_ID: ${OVOS_ID}"
        ;;
esac

case "${DEPLOYMENT}" in
    stable|lts|development|experiment)
        ;;
    *)
        error "Invalid DEPLOYMENT value: ${DEPLOYMENT}"
        ;;
esac

RUNTIME_VERSION="${VERSION_MAJOR}.${VERSION_MINOR}.${VERSION_BUILD}"

case "${RUNTIME_VERSION}" in
    ''|*[!A-Za-z0-9._+~-]*)
        error "Invalid Runtime version: ${RUNTIME_VERSION}"
        ;;
esac

###############################################################################
# Prepare the filesystem layout required by a systemd Portable Service base.
#
# These directories are mount points used when the portable image is attached.
# Reject symlinks rather than silently creating content outside TARGET_DIR.
###############################################################################

ensure_directory() {
    directory="$1"

    if [ -L "${directory}" ]; then
        error "Portable Service mount point must not be a symlink: ${directory}"
    fi

    mkdir -p "${directory}"
    [ -d "${directory}" ] \
        || error "Portable Service mount point is not a directory: ${directory}"
}

for directory in \
    "${TARGET_DIR}/proc" \
    "${TARGET_DIR}/sys" \
    "${TARGET_DIR}/dev" \
    "${TARGET_DIR}/home" \
    "${TARGET_DIR}/run" \
    "${TARGET_DIR}/run/user" \
    "${TARGET_DIR}/tmp" \
    "${TARGET_DIR}/var" \
    "${TARGET_DIR}/var/tmp"; do
    ensure_directory "${directory}"
done

# /tmp and /var/tmp must be writable by all users, with the sticky bit set.
chmod 1777 "${TARGET_DIR}/tmp" "${TARGET_DIR}/var/tmp"

###############################################################################
# Ensure the portable image has regular machine-id and resolver files.
#
# A symlink would point into the Host filesystem or to a runtime-specific path,
# so replace symlinks with regular files. Preserve existing regular files.
###############################################################################

ensure_regular_file() {
    file_path="$1"

    if [ -L "${file_path}" ]; then
        rm -f "${file_path}"
    fi

    if [ ! -e "${file_path}" ]; then
        : > "${file_path}"
    fi

    [ -f "${file_path}" ] \
        || error "Expected a regular file for Portable Service: ${file_path}"
}

ensure_directory "${TARGET_DIR}/etc"
ensure_regular_file "${TARGET_DIR}/etc/machine-id"
ensure_regular_file "${TARGET_DIR}/etc/resolv.conf"

###############################################################################
# Generate Runtime os-release metadata.
###############################################################################

# The product version and Runtime ABI compatibility level are independent.
# Bump SYSEXT_LEVEL only when existing Layer 3 ABI compatibility breaks.
OS_RELEASE_DIR="${TARGET_DIR}/usr/lib"
OS_RELEASE_FILE="${OS_RELEASE_DIR}/os-release"

mkdir -p "${OS_RELEASE_DIR}"

cat > "${OS_RELEASE_FILE}" <<EOF_RELEASE
NAME="${OVOS_NAME}"
VERSION="${RUNTIME_VERSION} Runtime"
ID=${OVOS_ID}
VERSION_ID=${RUNTIME_VERSION}
ARCHITECTURE=${RUNTIME_ARCHITECTURE}
SYSEXT_LEVEL=${RUNTIME_SYSEXT_LEVEL}
PRETTY_NAME="${OVOS_NAME} ${RUNTIME_VERSION} Layer 2 Runtime"
VARIANT="${OVOS_NAME} Layer 2 Runtime"
VARIANT_ID=ovos-runtime
RELEASE_TYPE=${DEPLOYMENT}
HOME_URL=https://github.com/OpenVoiceOS/OpenVoiceOS
DOCUMENTATION_URL=https://github.com/OpenVoiceOS/OpenVoiceOS/tree/develop/documentation
SUPPORT_URL=https://github.com/OpenVoiceOS/OpenVoiceOS/issues
EOF_RELEASE

chmod 0644 "${OS_RELEASE_FILE}"

info "Runtime Portable Service filesystem layout prepared"
printf '  Mount points       : %s\n' "${TARGET_DIR}/{proc,sys,dev,run,tmp,var/tmp}"
printf '  Machine ID          : %s\n' "${TARGET_DIR}/etc/machine-id"
printf '  Resolver config     : %s\n' "${TARGET_DIR}/etc/resolv.conf"
printf '  os-release          : %s\n' "${OS_RELEASE_FILE}"
printf '  Runtime version     : %s\n' "${RUNTIME_VERSION}"
printf '  Runtime architecture: %s\n' "${RUNTIME_ARCHITECTURE}"
printf '  Runtime SYSEXT_LEVEL: %s\n' "${RUNTIME_SYSEXT_LEVEL}"

#!/usr/bin/env bash
# Build one Layer 3 Portable using isolated Buildroot build, PPD and host views.
# Run from the repository root via: ./scripts/enter.sh make layer3-build PORTABLE=...

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
BUILDROOT_EXTERNAL="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
REPO_ROOT="$(cd -- "$BUILDROOT_EXTERNAL/.." && pwd -P)"
BUILDROOT="$REPO_ROOT/buildroot"
PORTABLE_CONFIG_DIR="$BUILDROOT_EXTERNAL/configs/portables"
OUTPUT_ROOT="${OUTPUT_ROOT:-$REPO_ROOT/buildroot.output}"
LAYER2_OUTPUT="${LAYER2_OUTPUT:-$OUTPUT_ROOT/runtime}"
LAYER2_JOBS="${LAYER2_JOBS:-$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 1)}"
LOG_DIR="${LOG_DIR:-$OUTPUT_ROOT/logs}"
PORTABLE_NAME="${PORTABLE:-}"

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

RECONFIGURE="${LAYER3_RECONFIGURE:-0}"

case "$RECONFIGURE" in
    0|1) ;;
    *) fail "LAYER3_RECONFIGURE must be 0 or 1 (got: $RECONFIGURE)" ;;
esac

case "$PORTABLE_NAME" in
    "") fail "Specify PORTABLE=<portable_name>." ;;
    *[!a-zA-Z0-9_-]*) fail "Invalid portable name: $PORTABLE_NAME" ;;
esac

[[ -d "$BUILDROOT" && -f "$BUILDROOT/Makefile" ]] || fail "Buildroot source tree not found: $BUILDROOT"
[[ -d "$BUILDROOT_EXTERNAL" ]] || fail "Buildroot external tree not found: $BUILDROOT_EXTERNAL"
[[ -d "$LAYER2_OUTPUT" ]] || fail "Layer 2 output directory not found: $LAYER2_OUTPUT"
LAYER2_OUTPUT="$(cd -- "$LAYER2_OUTPUT" && pwd -P)"
grep -Fq 'OVOS_SKIP_HOST_FINALIZE' "$BUILDROOT/Makefile" || \
    fail "Required local Buildroot host-finalize patch is missing"

CONFIG_FILE="$PORTABLE_CONFIG_DIR/${PORTABLE_NAME}_defconfig"
[[ -s "$CONFIG_FILE" ]] || fail "Portable defconfig not found or empty: $CONFIG_FILE"

# Keep the historical naming convention: ovos_messagebus -> ovos-messagebus.
PORTABLE_SLUG="$(printf '%s' "$PORTABLE_NAME" | tr '_' '-')"
OUTPUT="$OUTPUT_ROOT/portables/$PORTABLE_SLUG"
OVERLAY_ROOT="$OUTPUT_ROOT/portables/_overlay-workspaces/$PORTABLE_SLUG"

LOWER_BUILD="$LAYER2_OUTPUT/build"
LOWER_PPD="$LAYER2_OUTPUT/per-package"
LOWER_HOST="$LAYER2_OUTPUT/host"

BUILD_UPPER="$OVERLAY_ROOT/build/upper"
BUILD_WORK="$OVERLAY_ROOT/build/work"
BUILD_MERGED="$OVERLAY_ROOT/build/merged"
PPD_UPPER="$OVERLAY_ROOT/per-package/upper"
PPD_WORK="$OVERLAY_ROOT/per-package/work"
PPD_MERGED="$OVERLAY_ROOT/per-package/merged"
HOST_UPPER="$OVERLAY_ROOT/host/upper"
HOST_WORK="$OVERLAY_ROOT/host/work"
HOST_MERGED="$OVERLAY_ROOT/host/merged"

CONFIG_UPPER_DIR="$BUILD_UPPER/buildroot-config"
CONFIG_UPPER_FILE="$CONFIG_UPPER_DIR/.config"
CONFIG_DIR="$BUILD_MERGED/buildroot-config"
LOG_FILE="$LOG_DIR/buildroot_layer3_${PORTABLE_NAME}_output.txt"
CONFIG_INPUT_HASH_FILE="$OUTPUT/.layer3-config-input.sha256"
CONFIG_PENDING_HASH_FILE="$OUTPUT/.layer3-config-pending.sha256"

# LAYER3_RECONFIGURE_TRANSACTION
CONFIG_TMP_DIR=""
CONFIG_INSTALL_TMP=""
CONFIG_RESTORE_TMP=""
CONFIG_FIRST_BACKUP_TMP=""
CONFIG_RECONFIGURE_BACKUP=""
CONFIG_RECONFIGURE_ACTIVE=0

[[ -s "$LAYER2_OUTPUT/.config" ]] || fail "Layer 2 .config is missing: $LAYER2_OUTPUT/.config"
[[ -s "$LAYER2_OUTPUT/images/rootfs.tar" ]] || fail "Layer 2 images/rootfs.tar is missing"
CONFIG_INPUT_HASH="$(sha256sum "$LAYER2_OUTPUT/.config" "$CONFIG_FILE" | sha256sum | awk '{print $1}')"
for lower in "$LOWER_BUILD" "$LOWER_PPD" "$LOWER_HOST"; do
    [[ -d "$lower" ]] || fail "Required Layer 2 directory is missing: $lower"
done

# Derive the staging path from Layer 2's compatibility symlink rather than
# hard-coding the toolchain tuple in this script.
LAYER2_STAGING_REAL="$(readlink -f -- "$LAYER2_OUTPUT/staging" 2>/dev/null || true)"
[[ -n "$LAYER2_STAGING_REAL" ]] || fail "Cannot resolve Layer 2 staging symlink"
case "$LAYER2_STAGING_REAL" in
    "$LOWER_HOST"/*) STAGING_RELATIVE="${LAYER2_STAGING_REAL#"$LOWER_HOST"/}" ;;
    *) fail "Layer 2 staging does not resolve inside Layer 2 host/: $LAYER2_STAGING_REAL" ;;
esac

STAGING_DIR="$HOST_MERGED/$STAGING_RELATIVE"

# Only hash the small, specific Layer 2 artifacts that Layer 3 must never
# modify. The build/ and host/ lower trees are protected structurally by
# OverlayFS; PPD may intentionally hardlink files from its lower tree.
file_hash() {
    sha256sum -- "$1" | awk '{print $1}'
}

file_state() {
    local path="$1"
    if [[ -f "$path" ]]; then
        printf 'FILE:%s\n' "$(file_hash "$path")"
    elif [[ ! -e "$path" && ! -L "$path" ]]; then
        printf 'MISSING\n'
    else
        fail "Expected a regular file or missing path while capturing state: $path"
    fi
}

printf '=== Layer 3 build: %s ===\n' "$PORTABLE_NAME"
printf 'Layer 2 output: %s\n' "$LAYER2_OUTPUT"
printf 'Layer 3 output: %s\n' "$OUTPUT"
printf 'Overlay workspace: %s\n' "$OVERLAY_ROOT"
printf 'Staging relative path: %s\n' "$STAGING_RELATIVE"
printf 'Buildroot commit: %s\n' "$(git -C "$BUILDROOT" rev-parse HEAD)"

# Refuse to silently reuse a Layer 3 configuration after its Layer 2 base or
# portable fragment changed. Reconfiguration/invalidation is a separate,
# explicit operation; existing config and upper data are never discarded here.
if [[ "$RECONFIGURE" == "1" ]]; then
    printf 'Explicit Layer 3 configuration reconfiguration requested.\n'
else
    if [[ -f "$CONFIG_PENDING_HASH_FILE" ]]; then
        PENDING_HASH="$(cat -- "$CONFIG_PENDING_HASH_FILE")"
        [[ "$PENDING_HASH" == "$CONFIG_INPUT_HASH" ]] || \
            fail "Pending Layer 3 configuration does not match current inputs; reconfiguration required"
    elif [[ -f "$CONFIG_INPUT_HASH_FILE" ]]; then
        SAVED_CONFIG_INPUT_HASH="$(cat -- "$CONFIG_INPUT_HASH_FILE")"
        [[ "$SAVED_CONFIG_INPUT_HASH" == "$CONFIG_INPUT_HASH" ]] || \
            fail "Layer 2 .config or portable fragment changed; run with LAYER3_RECONFIGURE=1"
    fi
fi

# Capture only the small Layer 2 files whose contents must remain unchanged.
printf '\n=== Capture minimal Layer 2 baseline ===\n'
L2_CONFIG_STATE="$(file_state "$LAYER2_OUTPUT/.config")"
L2_ROOTFS_STATE="$(file_state "$LAYER2_OUTPUT/images/rootfs.tar")"
MESON_TEMPLATE="$LOWER_HOST/etc/meson/cross-compilation.conf.in"
MESON_CONFIG="$LOWER_HOST/etc/meson/cross-compilation.conf"
L2_MESON_TEMPLATE_STATE="$(file_state "$MESON_TEMPLATE")"
L2_MESON_CONFIG_STATE="$(file_state "$MESON_CONFIG")"
printf 'Captured Layer 2 .config, rootfs.tar and the two known Meson cross files.\n'
printf 'No full-tree hashing: OverlayFS provides build/host write isolation; PPD hardlinks are intentional.\n'

# Create persistent upper/work/mountpoint directories. Never clear existing
# upper data; the kernel manages its internal work/work directory.
prepare_overlay() {
    local label="$1" lower="$2" upper="$3" work="$4" merged="$5"

    [[ -d "$lower" ]] || fail "$label lower directory is missing: $lower"
    mkdir -p -- "$upper" "$work" "$merged"

    if mountpoint -q -- "$merged"; then
        fail "$label OverlayFS is already mounted: $merged"
    fi

    # The kernel owns the internal "$work/work" directory. It may contain
    # a reusable 0:0 whiteout (for example #535f) from the previous mount;
    # OverlayFS cleans/recreates that directory itself during mount. Never
    # remove or inspect its contents from this script. Reject only unexpected
    # siblings in the outer work directory.
    if [[ -L "$work/work" || ( -e "$work/work" && ! -d "$work/work" ) ]]; then
        fail "$label OverlayFS internal work path is not a directory: $work/work"
    fi
    unexpected_work_entry="$(find "$work" -mindepth 1 -maxdepth 1 ! -name work -print -quit)"
    [[ -z "$unexpected_work_entry" ]] || \
        fail "$label outer work directory contains an unexpected entry: $unexpected_work_entry"
    if [[ -n "$(find "$merged" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
        fail "$label OverlayFS mountpoint is not empty: $merged"
    fi

    local upper_dev work_dev
    upper_dev="$(stat -c %d "$upper")"
    work_dev="$(stat -c %d "$work")"
    [[ "$upper_dev" == "$work_dev" ]] || fail "$label upper and work directories are on different filesystems"
}

mkdir -p -- "$OUTPUT" "$CONFIG_UPPER_DIR" "$LOG_DIR"
prepare_overlay build "$LOWER_BUILD" "$BUILD_UPPER" "$BUILD_WORK" "$BUILD_MERGED"
prepare_overlay per-package "$LOWER_PPD" "$PPD_UPPER" "$PPD_WORK" "$PPD_MERGED"
prepare_overlay host "$LOWER_HOST" "$HOST_UPPER" "$HOST_WORK" "$HOST_MERGED"

cleanup() {
    local status=$?
    trap - EXIT INT TERM

    # Roll back only an uncommitted reconfiguration. The permanent
    # .config.before-reconfigure snapshot is deliberately retained.
    if [[ "$CONFIG_RECONFIGURE_ACTIVE" == "1" ]]; then
        if [[ -n "$CONFIG_RECONFIGURE_BACKUP" && -s "$CONFIG_RECONFIGURE_BACKUP" ]]; then
            if CONFIG_RESTORE_TMP="$(mktemp "$CONFIG_UPPER_DIR/.config.restore.XXXXXX")"; then
                if cp -a -- "$CONFIG_RECONFIGURE_BACKUP" "$CONFIG_RESTORE_TMP" && \
                   mv -f -- "$CONFIG_RESTORE_TMP" "$CONFIG_UPPER_FILE"; then
                    CONFIG_RESTORE_TMP=""
                    CONFIG_RECONFIGURE_ACTIVE=0
                    printf 'Restored previous Layer 3 Kconfig after failed reconfiguration.\n' >&2
                else
                    printf 'ERROR: Could not restore previous Layer 3 Kconfig. Backup retained at %s\n' "$CONFIG_RECONFIGURE_BACKUP" >&2
                    status=1
                fi
            else
                printf 'ERROR: Could not create temporary file to restore Layer 3 Kconfig. Backup retained at %s\n' "$CONFIG_RECONFIGURE_BACKUP" >&2
                status=1
            fi
        else
            printf 'ERROR: Reconfiguration failed but its rollback backup is unavailable: %s\n' "$CONFIG_RECONFIGURE_BACKUP" >&2
            status=1
        fi
    fi

    if [[ "$CONFIG_RECONFIGURE_ACTIVE" == "0" && -n "$CONFIG_RECONFIGURE_BACKUP" && -e "$CONFIG_RECONFIGURE_BACKUP" ]]; then
        if rm -f -- "$CONFIG_RECONFIGURE_BACKUP"; then
            CONFIG_RECONFIGURE_BACKUP=""
        else
            printf 'WARNING: Could not remove rollback backup: %s\n' "$CONFIG_RECONFIGURE_BACKUP" >&2
            status=1
        fi
    fi

    for temporary_path in "$CONFIG_TMP_DIR" "$CONFIG_INSTALL_TMP" "$CONFIG_RESTORE_TMP" "$CONFIG_FIRST_BACKUP_TMP" "$CONFIG_PENDING_HASH_FILE.tmp"; do
        if [[ -n "$temporary_path" && -e "$temporary_path" ]]; then
            if [[ -d "$temporary_path" ]]; then
                rm -rf -- "$temporary_path" || status=1
            else
                rm -f -- "$temporary_path" || status=1
            fi
        fi
    done

    # Unmount in reverse dependency order. Keep all uppers and work data.
    for mountpoint_path in "$HOST_MERGED" "$PPD_MERGED" "$BUILD_MERGED"; do
        if mountpoint -q -- "$mountpoint_path"; then
            if ! sudo umount -- "$mountpoint_path"; then
                printf 'ERROR: Could not unmount %s\n' "$mountpoint_path" >&2
                status=1
            fi
        fi
    done

    # Leave OverlayFS internal work/work entries to the kernel. They are
    # not project data and are cleaned/reused by the next OverlayFS mount.

    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mount_overlay() {
    local label="$1" lower="$2" upper="$3" work="$4" merged="$5"
    printf '=== Mount Layer 2 %s OverlayFS ===\n' "$label"
    sudo mount -t overlay overlay -o "lowerdir=$lower,upperdir=$upper,workdir=$work" "$merged"
    mountpoint -q -- "$merged" || fail "$label OverlayFS mount did not become active"
}

mount_overlay build "$LOWER_BUILD" "$BUILD_UPPER" "$BUILD_WORK" "$BUILD_MERGED"
mount_overlay per-package "$LOWER_PPD" "$PPD_UPPER" "$PPD_WORK" "$PPD_MERGED"
mount_overlay host "$LOWER_HOST" "$HOST_UPPER" "$HOST_WORK" "$HOST_MERGED"

printf '\n=== Active Layer 3 OverlayFS mounts ===\n'
findmnt -T "$BUILD_MERGED" -o TARGET,SOURCE,FSTYPE
findmnt -T "$PPD_MERGED" -o TARGET,SOURCE,FSTYPE
findmnt -T "$HOST_MERGED" -o TARGET,SOURCE,FSTYPE

# Verify the shared host tools and the target sysroot are available through
# the host overlay. The cross-compiler execution/compile path was independently
# proven before this integration.
for tool in python3.14 pkgconf cmake fakeroot patchelf aarch64-OpenVoiceOS-linux-gnu-gcc; do
    [[ -x "$HOST_MERGED/bin/$tool" ]] || fail "Layer 2 host tool is unavailable through host overlay: $tool"
done
[[ -d "$STAGING_DIR" ]] || fail "Layer 2 target sysroot is unavailable through host overlay: $STAGING_DIR"

# Buildroot creates these compatibility symlinks under O=. If they already
# exist from the previous experiment, point them at the host-overlay view now.
for link in "$OUTPUT/host" "$OUTPUT/staging"; do
    if [[ -e "$link" && ! -L "$link" ]]; then
        fail "Expected a symlink but found a non-symlink Layer 3 path: $link"
    fi
done
ln -sfn -- "$HOST_MERGED" "$OUTPUT/host"
ln -sfn -- "$STAGING_DIR" "$OUTPUT/staging"

# Preserve and reuse the existing persistent Kconfig file. On first build,
# merge Layer 2 + the portable fragment, then move the result into the build
# OverlayFS upper and expose it through O=/.config as a stable symlink.
if [[ "$RECONFIGURE" == "1" ]]; then
    [[ -L "$OUTPUT/.config" ]] || fail "Cannot reconfigure: expected existing Layer 3 .config symlink"
    [[ -s "$CONFIG_UPPER_FILE" ]] || fail "Cannot reconfigure: persistent Layer 3 Kconfig is missing"

    CONFIG_LINK_REAL="$(readlink -f -- "$OUTPUT/.config" 2>/dev/null || true)"
    CONFIG_UPPER_REAL="$(readlink -f -- "$CONFIG_UPPER_FILE" 2>/dev/null || true)"
    [[ -n "$CONFIG_LINK_REAL" && "$CONFIG_LINK_REAL" == "$CONFIG_UPPER_REAL" ]] || \
        fail "Layer 3 .config symlink does not resolve to the persistent OverlayFS Kconfig file"

    # Preserve the configuration that existed before the first reconfiguration.
    CONFIG_BACKUP="$OUTPUT/.config.before-reconfigure"
    if [[ ! -e "$CONFIG_BACKUP" ]]; then
        CONFIG_FIRST_BACKUP_TMP="$(mktemp "$OUTPUT/.config.before-reconfigure.XXXXXX")"
        cp -a -- "$CONFIG_UPPER_FILE" "$CONFIG_FIRST_BACKUP_TMP"
        mv -- "$CONFIG_FIRST_BACKUP_TMP" "$CONFIG_BACKUP"
        CONFIG_FIRST_BACKUP_TMP=""
    fi
    [[ -s "$CONFIG_BACKUP" ]] || fail "Permanent pre-reconfiguration backup is missing or empty: $CONFIG_BACKUP"

    # A separate transaction backup allows automatic rollback on any later error.
    CONFIG_RECONFIGURE_BACKUP="$(mktemp "$OUTPUT/.config.rollback.XXXXXX")"
    if ! cp -a -- "$CONFIG_UPPER_FILE" "$CONFIG_RECONFIGURE_BACKUP"; then
        rm -f -- "$CONFIG_RECONFIGURE_BACKUP"
        CONFIG_RECONFIGURE_BACKUP=""
        fail "Could not create Kconfig rollback backup"
    fi
    CONFIG_RECONFIGURE_ACTIVE=1

    CONFIG_TMP_DIR="$(mktemp -d "$OUTPUT/.layer3-config.XXXXXX")"
    printf '\n=== Rebuild Layer 3 configuration from Layer 2 + portable fragment ===\n'

    KCONFIG_CONFIG="$CONFIG_TMP_DIR/.config" CONFIG_=BR2_ \
        "$BUILDROOT/support/kconfig/merge_config.sh" \
        -m -O "$CONFIG_TMP_DIR" \
        "$LAYER2_OUTPUT/.config" "$CONFIG_FILE"

    [[ -s "$CONFIG_TMP_DIR/.config" ]] || fail "Merged Layer 3 configuration was not created"

    # Install atomically inside the OverlayFS upper, preserving the .config symlink.
    CONFIG_INSTALL_TMP="$(mktemp "$CONFIG_UPPER_DIR/.config.reconfigure.XXXXXX")"
    cp -a -- "$CONFIG_TMP_DIR/.config" "$CONFIG_INSTALL_TMP"
    mv -f -- "$CONFIG_INSTALL_TMP" "$CONFIG_UPPER_FILE"
    CONFIG_INSTALL_TMP=""

    rm -rf -- "$CONFIG_TMP_DIR"
    CONFIG_TMP_DIR=""
elif [[ -L "$OUTPUT/.config" ]]; then
    [[ -s "$CONFIG_UPPER_FILE" ]] || fail "Layer 3 persistent Kconfig file is missing or empty: $CONFIG_UPPER_FILE"
    CONFIG_LINK_REAL="$(readlink -f -- "$OUTPUT/.config" 2>/dev/null || true)"
    CONFIG_UPPER_REAL="$(readlink -f -- "$CONFIG_UPPER_FILE" 2>/dev/null || true)"
    [[ -n "$CONFIG_LINK_REAL" && "$CONFIG_LINK_REAL" == "$CONFIG_UPPER_REAL" ]] || \
        fail "Layer 3 .config symlink does not resolve to the persistent OverlayFS Kconfig file: $(readlink -- "$OUTPUT/.config")"
elif [[ -e "$OUTPUT/.config" ]]; then
    [[ -f "$OUTPUT/.config" ]] || fail "Layer 3 .config exists but is not a regular file or expected symlink"
    if [[ ! -e "$OUTPUT/.config.before-overlay" ]]; then
        cp -a -- "$OUTPUT/.config" "$OUTPUT/.config.before-overlay"
    fi
    if [[ -e "$CONFIG_UPPER_FILE" ]]; then
        cmp -s -- "$OUTPUT/.config" "$CONFIG_UPPER_FILE" || \
            fail "Existing Layer 3 .config differs from persistent OverlayFS Kconfig; preserving both and stopping"
    else
        cp -a -- "$OUTPUT/.config" "$CONFIG_UPPER_FILE"
    fi
    [[ ! -e "$OUTPUT/.config.pre-host-overlay" ]] || fail "Refusing to overwrite existing .config.pre-host-overlay"
    mv -- "$OUTPUT/.config" "$OUTPUT/.config.pre-host-overlay"
    ln -s -- "$CONFIG_UPPER_FILE" "$OUTPUT/.config"
elif [[ -e "$CONFIG_UPPER_FILE" ]]; then
    ln -s -- "$CONFIG_UPPER_FILE" "$OUTPUT/.config"
else
    printf '\n=== Merge Layer 2 and portable configuration ===\n'
    CONFIG_=BR2_ "$BUILDROOT/support/kconfig/merge_config.sh" -m -O "$OUTPUT" "$LAYER2_OUTPUT/.config" "$CONFIG_FILE"
    [[ -s "$OUTPUT/.config" && ! -L "$OUTPUT/.config" ]] || fail "merge_config.sh did not create a regular Layer 3 .config"
    if [[ ! -e "$OUTPUT/.config.before-overlay" ]]; then
        cp -a -- "$OUTPUT/.config" "$OUTPUT/.config.before-overlay"
    fi
    mv -- "$OUTPUT/.config" "$CONFIG_UPPER_FILE"
    ln -s -- "$CONFIG_UPPER_FILE" "$OUTPUT/.config"
fi

mkdir -p -- "$CONFIG_DIR"
[[ -s "$CONFIG_DIR/.config" ]] || fail "Kconfig file is not visible inside the build OverlayFS CONFIG_DIR"

# Pass all path overrides to both the initial Buildroot make and its recursive
# syncconfig call. The latter does not inherit ordinary command-line overrides.
EXTRA_MAKE_ARGS="O=$OUTPUT CONFIG_DIR=$CONFIG_DIR BUILD_DIR=$BUILD_MERGED PER_PACKAGE_DIR=$PPD_MERGED BR2_HOST_DIR=$HOST_MERGED OVOS_SKIP_HOST_FINALIZE=1 BR2_EXTERNAL=$BUILDROOT_EXTERNAL"
MAKE_ARGS=(
    "O=$OUTPUT"
    "CONFIG_DIR=$CONFIG_DIR"
    "BUILD_DIR=$BUILD_MERGED"
    "PER_PACKAGE_DIR=$PPD_MERGED"
    "BR2_HOST_DIR=$HOST_MERGED"
    "OVOS_SKIP_HOST_FINALIZE=1"
    "BR2_EXTERNAL=$BUILDROOT_EXTERNAL"
)

printf '\n=== Normalize Layer 3 Buildroot configuration ===\n'
make -C "$BUILDROOT" "${MAKE_ARGS[@]}" "EXTRAMAKEARGS=$EXTRA_MAKE_ARGS" olddefconfig

# Confirm that requested portable symbols survived Kconfig normalization.
while IFS= read -r requested || [[ -n "$requested" ]]; do
    case "$requested" in
        BR2_*=*)
            symbol="${requested%%=*}"
            ;;
        '# BR2_'*' is not set')
            symbol="${requested#\# }"
            symbol="${symbol% is not set}"
            ;;
        *) continue ;;
    esac
    actual="$(grep -E "^${symbol}=|^# ${symbol} is not set$" "$CONFIG_DIR/.config" || true)"
    [[ "$actual" == "$requested" ]] || fail "Buildroot did not retain requested setting: $requested (actual: ${actual:-missing})"
done < "$CONFIG_FILE"
grep -Fqx 'BR2_PER_PACKAGE_DIRECTORIES=y' "$CONFIG_DIR/.config" || fail "Layer 2 PPD configuration was not retained"

if [[ "$RECONFIGURE" == "1" ]]; then
    printf '\n=== Commit reconfigured Layer 3 configuration ===\n'
    printf '%s\n' "$CONFIG_INPUT_HASH" > "$CONFIG_PENDING_HASH_FILE.tmp"
    mv -f -- "$CONFIG_PENDING_HASH_FILE.tmp" "$CONFIG_PENDING_HASH_FILE"
    CONFIG_RECONFIGURE_ACTIVE=0
    printf 'Layer 3 configuration successfully reconfigured.\n'
    printf 'Pending fingerprint: %s\n' "$CONFIG_PENDING_HASH_FILE"
    printf 'No Layer 3 build performed.\n'
    exit 0
fi

printf '\n=== Build Layer 3 portable: %s ===\n' "$PORTABLE_NAME"
make -j"$LAYER2_JOBS" -C "$BUILDROOT" "${MAKE_ARGS[@]}" "EXTRAMAKEARGS=$EXTRA_MAKE_ARGS" 2>&1 | tee "$LOG_FILE"

[[ -s "$OUTPUT/images/rootfs.tar" ]] || fail "Layer 3 images/rootfs.tar was not created"
ROOTFS_HASH="$(file_hash "$OUTPUT/images/rootfs.tar")"

# The Meson target-finalize hook must now write through the host OverlayFS.
for meson_file in cross-compilation.conf.in cross-compilation.conf; do
    path="$HOST_UPPER/etc/meson/$meson_file"
    [[ -s "$path" ]] || fail "Expected Meson cross file was not captured in Layer 3 host upper: $path"
    grep -Fq -- "$HOST_MERGED" "$path" || fail "Meson cross file does not reference the Layer 3 host merged view: $path"
    if grep -Fq -- "$LOWER_HOST/" "$path"; then
        fail "Meson cross file still contains a direct Layer 2 host path: $path"
    fi
done

printf '\n=== Unmount Layer 3 OverlayFS views ===\n'
sudo umount -- "$HOST_MERGED"
sudo umount -- "$PPD_MERGED"
sudo umount -- "$BUILD_MERGED"

for mountpoint_path in "$HOST_MERGED" "$PPD_MERGED" "$BUILD_MERGED"; do
    mountpoint -q -- "$mountpoint_path" && fail "OverlayFS remained mounted after cleanup: $mountpoint_path"
done

[[ -s "$OUTPUT/images/rootfs.tar" ]] || fail "Layer 3 rootfs.tar disappeared after unmount"
[[ "$ROOTFS_HASH" == "$(file_hash "$OUTPUT/images/rootfs.tar")" ]] || fail "Layer 3 rootfs.tar changed after unmount"

printf '\n=== Verify Layer 2 immutability ===\n'
GUARD_FAILURE=0
verify_unchanged() {
    local label="$1" expected="$2" actual="$3"
    if [[ "$expected" == "$actual" ]]; then
        printf 'UNCHANGED: %s\n' "$label"
    else
        printf 'CHANGED:   %s\n' "$label" >&2
        GUARD_FAILURE=1
    fi
}

verify_unchanged 'Layer 2 .config' "$L2_CONFIG_STATE" "$(file_state "$LAYER2_OUTPUT/.config")"
verify_unchanged 'Layer 2 images/rootfs.tar' "$L2_ROOTFS_STATE" "$(file_state "$LAYER2_OUTPUT/images/rootfs.tar")"
verify_unchanged 'Layer 2 host/etc/meson/cross-compilation.conf.in' "$L2_MESON_TEMPLATE_STATE" "$(file_state "$MESON_TEMPLATE")"
verify_unchanged 'Layer 2 host/etc/meson/cross-compilation.conf' "$L2_MESON_CONFIG_STATE" "$(file_state "$MESON_CONFIG")"

[[ "$GUARD_FAILURE" -eq 0 ]] || fail "One or more Layer 2 immutability guards failed; inspect the output before proceeding"

printf '\n=== Layer 3 build completed: %s ===\n' "$PORTABLE_NAME"
printf 'Layer 3 rootfs archive: %s/images/rootfs.tar (%s bytes)\n' "$OUTPUT" "$(stat -c %s "$OUTPUT/images/rootfs.tar")"
printf 'Layer 3 output: %s\n' "$OUTPUT"
printf 'Layer 3 OverlayFS workspace: %s\n' "$OVERLAY_ROOT"
printf 'Build log: %s\n' "$LOG_FILE"
printf '%s\n' "$CONFIG_INPUT_HASH" > "$CONFIG_INPUT_HASH_FILE.tmp"
mv -f -- "$CONFIG_INPUT_HASH_FILE.tmp" "$CONFIG_INPUT_HASH_FILE"
rm -f -- "$CONFIG_PENDING_HASH_FILE" "$CONFIG_PENDING_HASH_FILE.tmp"
printf 'Configuration input fingerprint: %s\n' "$CONFIG_INPUT_HASH"
printf 'Meson host files captured in: %s/etc/meson\n' "$HOST_UPPER"

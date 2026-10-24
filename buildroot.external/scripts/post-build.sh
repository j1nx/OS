#!/bin/sh

set -eu

# Define board directory and related variables
BOARD_DIR=$2
BOARD_TYPE=$(basename "${BOARD_DIR}")

# Source external metadata
. "${BR2_EXTERNAL_OPENVOICEOS_PATH}/meta"
. "${BOARD_DIR}/meta"

# Function to create and write os-release file
write_os_release() {
    os_release_file="${TARGET_DIR}/usr/lib/os-release"

    echo "Creating os-release at ${os_release_file}"

    {
        echo "NAME=\"${OVOS_NAME}\""
        echo "VERSION=\"${VERSION_MAJOR}.${VERSION_MINOR}.${VERSION_BUILD} ${BOARD_NAME}\""
        echo "ID=${OVOS_ID}"
        echo "VERSION_ID=${VERSION_MAJOR}.${VERSION_MINOR}.${VERSION_BUILD}"
        echo "PRETTY_NAME=\"${OVOS_NAME} ${VERSION_MAJOR}.${VERSION_MINOR}.${VERSION_BUILD} ${BOARD_NAME}\""
        echo "CPE_NAME=cpe:2.3:o:openvoiceos:${OVOS_ID}:${VERSION_MAJOR}.${VERSION_MINOR}.${VERSION_BUILD}:*:${DEPLOYMENT}:*:*:*:${BOARD_ID}:*"
        echo "HOME_URL=https://github.com/OpenVoiceOS/OpenVoiceOS"
        echo "DOCUMENTATION_URL=https://github.com/OpenVoiceOS/OpenVoiceOS/tree/develop/documentation"
        echo "SUPPORT_URL=https://github.com/OpenVoiceOS/OpenVoiceOS/issues"
        echo "VARIANT=\"${OVOS_NAME} - Buildroot Edition\""
        echo "VARIANT_ID=${OVOS_ID}-${BOARD_ID}-buildroot"
    } > "${os_release_file}"
}

# Function to copy files based on board type
copy_board_specific_files() {
    echo "Copying files for board type: ${BOARD_TYPE}"

    case "${BOARD_TYPE}" in
        rpi3|rpi4|rpi5)
            cp -f "${BOARD_DIR}/../cmdline.txt" "${BINARIES_DIR}/cmdline.txt"
            cp -a "${BOARD_DIR}/config.txt" "${TARGET_DIR}/boot/"
            cp -a "${BINARIES_DIR}/RPI_EFI.fd" "${TARGET_DIR}/boot/"
            cp -a "${BINARIES_DIR}/rpi-firmware/"*.dat "${TARGET_DIR}/boot/"
            cp -a "${BINARIES_DIR}/rpi-firmware/"*.elf "${TARGET_DIR}/boot/"
            cp -a "${BINARIES_DIR}/rpi-firmware/overlays" "${TARGET_DIR}/boot/"
            cp -a "${BASE_DIR}/build/linux-custom/arch/arm64/boot/dts/broadcom/"bcm2711*.dtb "${TARGET_DIR}/boot/"
            ;;
        ova|pc)
            # cp -f "${BOARD_DIR}/grub-efi.cfg" "${BINARIES_DIR}/efi-part/EFI/BOOT/grub.cfg"
            # cp -f "${BOARD_DIR}/cmdline.txt" "${BINARIES_DIR}"
            # cp -f "${BOARD_DIR}/sw-description" "${BINARIES_DIR}"
            ;;
        *)
            echo "No specific files to copy for board type: ${BOARD_TYPE}"
            ;;
    esac
}

# Copy one path from TARGET_DIR into the systemd factory tree
copy_to_systemd_factory() {
    factory_root="${TARGET_DIR}/usr/share/factory"
    factory_path="${1:?Missing factory path}"
    source="${TARGET_DIR}${factory_path}"
    destination="${factory_root}${factory_path}"

    # Nothing to copy when Buildroot did not install this path.
    if [ ! -e "${source}" ] && [ ! -L "${source}" ]; then
        echo "  Factory: ${factory_path} not present, skipping"
        return 0
    fi

    # The factory structure must be defined by rootfs-overlay.
    if [ -d "${source}" ] && [ ! -L "${source}" ]; then
        if [ ! -d "${destination}" ]; then
            echo "ERROR: factory destination directory is missing:"
            echo "       ${destination}"
            echo "       Define it in rootfs-overlay."
            return 1
        fi

        echo "  Factory: copying directory ${factory_path}"
        cp -a "${source}/." "${destination}/"
    else
        if [ ! -e "${destination}" ] && [ ! -L "${destination}" ]; then
            echo "ERROR: factory destination is missing:"
            echo "       ${destination}"
            echo "       Define it in rootfs-overlay."
            return 1
        fi

        echo "  Factory: copying ${factory_path}"
        cp -a "${source}" "${destination}"
    fi
}

populate_systemd_factory() {
    factory_root="${TARGET_DIR}/usr/share/factory"

    if [ ! -d "${factory_root}/etc" ]; then
        echo "ERROR: systemd factory directory is missing:"
        echo "       ${factory_root}/etc"
        echo "       Define the factory structure in rootfs-overlay."
        return 1
    fi

    echo ">>> Populating systemd factory"

    # POSIX sh: no arrays
    for factory_path in \
        /etc/locale.conf \
        /etc/nsswitch.conf \
        /etc/profile \
        /etc/profile.d \
        /etc/security \
        /etc/login.defs \
        /etc/sudoers \
        /etc/protocols \
        /etc/services \
        /etc/bluetooth \
        /etc/shells \
        /etc/ssh \
        /etc/ssl \
        /etc/wpa_supplicant.conf
    do
        copy_to_systemd_factory "${factory_path}" || return 1
    done

    # Configure OpenSSH security policy in the Factory.
    sshd_config="${factory_root}/etc/ssh/sshd_config"

    if [ ! -f "${sshd_config}" ]; then
        echo "ERROR: Factory sshd_config is missing:"
        echo "       ${sshd_config}"
        return 1
    fi

    # Avoid adding the policy more than once.
    if ! grep -Fqx '# BEGIN OVOS SSH POLICY' "${sshd_config}"; then
        cat >> "${sshd_config}" <<'EOF'

# BEGIN OVOS SSH POLICY
HostKey /var/lib/ssh/ssh_host_ed25519_key
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AuthenticationMethods publickey
AllowUsers ovos
# END OVOS SSH POLICY
EOF
    fi

    chmod 0644 "${sshd_config}"

    # Configure sudo to grant administrative access through wheel.
    sudoers_factory="${factory_root}/etc/sudoers"

    if [ ! -f "${sudoers_factory}" ]; then
        echo "ERROR: Factory sudoers file is missing:"
        echo "       ${sudoers_factory}"
        return 1
    fi

    # Fail rather than silently changing an unexpected upstream format.
    if [ "$(grep -Fxc '# %wheel ALL=(ALL:ALL) ALL' "${sudoers_factory}")" -ne 1 ]; then
        echo "ERROR: Expected default wheel rule not found exactly once."
        return 1
    fi

    if [ "$(grep -Fxc '%sudo ALL=(ALL:ALL) ALL' "${sudoers_factory}")" -ne 1 ]; then
        echo "ERROR: Expected default sudo-group rule not found exactly once."
        return 1
    fi

    sed -i \
        -e 's/^# %wheel ALL=(ALL:ALL) ALL$/%wheel ALL=(ALL:ALL) ALL/' \
        -e 's/^%sudo ALL=(ALL:ALL) ALL$/# %sudo ALL=(ALL:ALL) ALL/' \
        "${sudoers_factory}"

    chmod 0440 "${sudoers_factory}"

    echo ">>> Systemd factory population complete"
}

# Main function to execute script logic
main() {
    write_os_release
    populate_systemd_factory
    copy_board_specific_files
}

# Ensure the script is called with the correct number of arguments
if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <build_dir> <board_dir>"
    exit 1
fi

# Call the main function
main

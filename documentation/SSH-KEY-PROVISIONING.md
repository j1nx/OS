# First-boot SSH public-key provisioning

OpenVoiceOS accepts SSH public keys for the `ovos` account. The general OS image does not contain a user-specific public key or any SSH private key. SSH password authentication and direct root login remain disabled.

## Before the first boot

1. Generate an SSH key on the computer you will administer the device from, or use an existing key. For example:

   ```sh
   ssh-keygen -t ed25519 -a 64 -f ~/.ssh/ovos_ed25519
   ```

2. Flash the OpenVoiceOS image to the target device's boot medium.
3. Before powering on the device for the first time, open the EFI System Partition (the FAT partition containing the `EFI` directory) on your computer.
4. At the root of that partition, create a directory named `ovos` and place the **public** key file at `ovos/authorized_keys`. The on-device path is `/boot/ovos/authorized_keys`.
5. Put one ordinary OpenSSH public-key line per key in the file, for example the single line from `~/.ssh/ovos_ed25519.pub`. Blank lines and lines beginning with `#` are ignored. Do not put private keys or `authorized_keys` options in this file.
6. Eject/unmount the boot partition safely, insert the medium in the device, and boot it.

On first boot, `ovos-ssh-key-provision.service` waits until `/boot` and the persistent `/home/ovos` filesystem are mounted, validates each public key with `ssh-keygen`, and imports valid keys into `/home/ovos/.ssh/authorized_keys`. The `.ssh` directory is `0700`; `authorized_keys` is `0600`; both are owned by `ovos:ovos`. Existing authorized keys are preserved and exact duplicate lines are not added.

The service runs before `sshd-extra.socket` starts. If a supplied file is malformed, provisioning fails and the TCP SSH socket stays unavailable rather than opening a partially provisioned SSH service. Correct the file and reboot; the import marker is only created after a successful import.

## Connecting

After the device is on the network, connect to its address with the private key corresponding to the public key you provisioned. For example:

```sh
ssh -i ~/.ssh/ovos_ed25519 ovos@DEVICE_ADDRESS
```

Verify the device's SSH host-key fingerprint through a trusted local console the first time you connect. The device generates its own host key and keeps it under `/var/lib/ssh`; host private keys are not embedded in the image.

For administrative tasks, log in as `ovos` and use `sudo -i`. Direct root login and SSH password authentication are disabled.

### Maintainer validation: initial password expiry

The current OS also expires the initial `ovos` password so a local first login must change it. Because `sshd` has `UsePAM yes`, validate key-only SSH login on a fresh boot **before** anyone has changed that password locally. Depending on the effective `/etc/pam.d/sshd` account stack, PAM may request a password change for the expired account; with SSH password and keyboard-interactive authentication disabled, that can prevent an SSH session from being established. This provisioning change deliberately does not modify PAM policy. If the fresh-boot test fails for this reason, inspect the active `sshd` PAM stack and design a service-specific first-login flow rather than enabling SSH password authentication or weakening the global PAM policy. The `pam_unix.so no_pass_expiry` option can let non-password authentication such as public-key SSH bypass password expiration, but that also means SSH itself will not force the password change; do not add it without deciding how first-login password change will still be enforced. See `pam_unix(8)` for the option's semantics.

## If no file was present at first boot

If `/boot/ovos/authorized_keys` did not exist on the first boot, the service records that the one-time import was considered and does not automatically trust a file added later. This prevents a key placed on removable boot media after deployment from silently granting access on the next reboot.

To provision a key later, use the local console, place the public key file on the boot partition as described above, then remove the one-time marker and reboot:

```sh
sudo rm -f /var/lib/ovos-ssh-provisioning/complete
sudo reboot
```

If the supplied file was invalid, the marker is not created and the service can retry on the next boot after the file has been corrected.

## Trust model

The ESP provisioning file contains public material, not a secret. The first-boot import is a physical provisioning interface: anyone who can alter the ESP before first boot can choose a key with administrative access as `ovos` (and then use `sudo`). This must be treated as a trusted installation step. The import is one-time; later key rotation should be performed through an authenticated `ovos` session rather than by casually changing the ESP file.

################################################################################
#
# ovos-rust-messagebus
#
################################################################################

OVOS_RUST_MESSAGEBUS_VERSION = 2.2.0
OVOS_RUST_MESSAGEBUS_SITE = $(call github,OscillateLabsLLC,ovos-rust-messagebus,v$(OVOS_RUST_MESSAGEBUS_VERSION))
OVOS_RUST_MESSAGEBUS_LICENSE = Apache-2.0
OVOS_RUST_MESSAGEBUS_LICENSE_FILES = LICENSE

$(eval $(cargo-package))

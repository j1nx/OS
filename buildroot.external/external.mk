include $(sort $(wildcard $(BR2_EXTERNAL_OPENVOICEOS_PATH)/package/*/*.mk))

.PHONY: linux-check-dotconfig
linux-check-dotconfig: linux-check-configuration-done
	CC=$(TARGET_CC) LD=$(TARGET_LD) srctree=$(LINUX_SRCDIR) \
	ARCH=$(if $(BR2_x86_64),x86,$(if $(BR2_arm)$(BR2_aarch64),arm,$(ARCH))) \
	SRCARCH=$(if $(BR2_x86_64),x86,$(if $(BR2_arm)$(BR2_aarch64),arm,$(ARCH))) \
	 $(BR2_EXTERNAL_OPENVOICEOS_PATH)/scripts/check-dotconfig.py \
		$(BR2_CHECK_DOTCONFIG_OPTS) \
		--src-kconfig $(LINUX_SRCDIR)Kconfig \
		--actual-config $(LINUX_SRCDIR).config \
		$(shell echo $(BR2_LINUX_KERNEL_CUSTOM_CONFIG_FILE) $(BR2_LINUX_KERNEL_CONFIG_FRAGMENT_FILES))

# Embed the public mkosi certificate in the Host kernel trust store. The
# private mkosi.key must never be copied into the kernel source or target.
define LINUX_OPENVOICEOS_STAGE_VERITY_TRUST_CERT
	set -eu; \
	src="$(BR2_EXTERNAL_OPENVOICEOS_PATH)/../mkosi.crt"; \
	dst="$(@D)/certs/ovos-mkosi.crt"; \
	test -r "$$src" || { echo "Missing OVOS dm-verity trust certificate: $$src" >&2; exit 1; }; \
	install -D -m 0644 "$$src" "$$dst"
endef
LINUX_PRE_BUILD_HOOKS += LINUX_OPENVOICEOS_STAGE_VERITY_TRUST_CERT

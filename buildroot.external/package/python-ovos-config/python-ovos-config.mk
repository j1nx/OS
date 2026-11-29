################################################################################
#
# python-ovos-config
#
################################################################################

PYTHON_OVOS_CONFIG_VERSION = 3.9.0a2
PYTHON_OVOS_CONFIG_COMMIT = 8d80b5922ad661c7d57a7edacf50191e8318aefb
PYTHON_OVOS_CONFIG_SOURCE = ovos-config-$(PYTHON_OVOS_CONFIG_COMMIT).tar.gz
PYTHON_OVOS_CONFIG_SITE = $(call github,OpenVoiceOS,ovos-config,$(PYTHON_OVOS_CONFIG_COMMIT))
PYTHON_OVOS_CONFIG_SETUP_TYPE = setuptools
PYTHON_OVOS_CONFIG_LICENSE = Apache-2.0
PYTHON_OVOS_CONFIG_LICENSE_FILES = LICENSE
PYTHON_OVOS_CONFIG_DEPENDENCIES = \
    python-pyyaml \
    python-combo-lock \
    python-dateutil \
    python-ovos-utils \
    python-ovos-spec-tools \
    python-rich-click \
    python-langcodes

$(eval $(python-package))

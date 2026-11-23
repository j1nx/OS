################################################################################
#
# python-ovos-config
#
################################################################################

PYTHON_OVOS_CONFIG_VERSION = 3.9.0a2
PYTHON_OVOS_CONFIG_SOURCE = ovos_config-$(PYTHON_OVOS_CONFIG_VERSION).tar.gz
PYTHON_OVOS_CONFIG_SITE = https://files.pythonhosted.org/packages/a5/7f/a6235b75f1dd4002c33e80c9098b78978a763b5a309ac5039c6f7c6eb037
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

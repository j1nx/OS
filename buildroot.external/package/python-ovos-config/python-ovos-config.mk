################################################################################
#
# python-ovos-config
#
################################################################################

PYTHON_OVOS_CONFIG_VERSION = 3.9.0a1
PYTHON_OVOS_CONFIG_SOURCE = ovos_config-$(PYTHON_OVOS_CONFIG_VERSION).tar.gz
PYTHON_OVOS_CONFIG_SITE = https://files.pythonhosted.org/packages/e2/cb/d1c8a1690ba26e1bcca3223547895e3982a33f5308c138de0834c4e9234e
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

################################################################################
#
# python-ovos-spec-tools
#
################################################################################

PYTHON_OVOS_SPEC_TOOLS_VERSION = 1.17.1a1
PYTHON_OVOS_SPEC_TOOLS_SOURCE = ovos_spec_tools-$(PYTHON_OVOS_SPEC_TOOLS_VERSION).tar.gz
PYTHON_OVOS_SPEC_TOOLS_SITE = https://files.pythonhosted.org/packages/f6/74/e90718eb8e18df6e1af3ea3a00632778290ba649de57855e4f5bc9908095
PYTHON_OVOS_SPEC_TOOLS_SETUP_TYPE = setuptools
PYTHON_OVOS_SPEC_TOOLS_LICENSE = Apache-2.0
PYTHON_OVOS_SPEC_TOOLS_LICENSE_FILES = LICENSE
PYTHON_OVOS_SPEC_TOOLS_DEPENDENCIES = python-linguatag

$(eval $(python-package))

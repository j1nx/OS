################################################################################
#
# python-ovos-spec-tools
#
################################################################################

PYTHON_OVOS_SPEC_TOOLS_VERSION = 1.17.1a2
PYTHON_OVOS_SPEC_TOOLS_COMMIT = acdc6cbf1a7655dad8e2743cef01d902ddfb6989
PYTHON_OVOS_SPEC_TOOLS_SOURCE = ovos-spec-tools-$(PYTHON_OVOS_SPEC_TOOLS_COMMIT).tar.gz
PYTHON_OVOS_SPEC_TOOLS_SITE = $(call github,OpenVoiceOS,ovos-spec-tools,$(PYTHON_OVOS_SPEC_TOOLS_COMMIT))
PYTHON_OVOS_SPEC_TOOLS_SETUP_TYPE = setuptools
PYTHON_OVOS_SPEC_TOOLS_LICENSE = Apache-2.0
PYTHON_OVOS_SPEC_TOOLS_LICENSE_FILES = LICENSE
PYTHON_OVOS_SPEC_TOOLS_DEPENDENCIES = python-linguatag

$(eval $(python-package))

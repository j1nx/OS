################################################################################
#
# python-ovos-spec-tools
#
################################################################################

PYTHON_OVOS_SPEC_TOOLS_VERSION = 1.17.2a1
PYTHON_OVOS_SPEC_TOOLS_COMMIT = a09536787da738042be3bf711df40e25158e7bb1
PYTHON_OVOS_SPEC_TOOLS_SOURCE = ovos-spec-tools-$(PYTHON_OVOS_SPEC_TOOLS_COMMIT).tar.gz
PYTHON_OVOS_SPEC_TOOLS_SITE = $(call github,OpenVoiceOS,ovos-spec-tools,$(PYTHON_OVOS_SPEC_TOOLS_COMMIT))
PYTHON_OVOS_SPEC_TOOLS_SETUP_TYPE = setuptools
PYTHON_OVOS_SPEC_TOOLS_LICENSE = Apache-2.0
PYTHON_OVOS_SPEC_TOOLS_LICENSE_FILES = LICENSE
PYTHON_OVOS_SPEC_TOOLS_DEPENDENCIES = python-linguatag

$(eval $(python-package))

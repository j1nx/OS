################################################################################
#
# python-ovos-yes-no-plugin
#
################################################################################

PYTHON_OVOS_YES_NO_PLUGIN_VERSION = 0.4.1a1
PYTHON_OVOS_YES_NO_PLUGIN_COMMIT = 536fe938eef37de2c0ec0081e5e577334bed80dd
PYTHON_OVOS_YES_NO_PLUGIN_SOURCE = ovos-YesNo-plugin-$(PYTHON_OVOS_YES_NO_PLUGIN_COMMIT).tar.gz
PYTHON_OVOS_YES_NO_PLUGIN_SITE = $(call github,OpenVoiceOS,ovos-YesNo-plugin,$(PYTHON_OVOS_YES_NO_PLUGIN_COMMIT))
PYTHON_OVOS_YES_NO_PLUGIN_SETUP_TYPE = setuptools
PYTHON_OVOS_YES_NO_PLUGIN_LICENSE = Apache-2.0
PYTHON_OVOS_YES_NO_PLUGIN_LICENSE_FILES = LICENSE
PYTHON_OVOS_YES_NO_PLUGIN_DEPENDENCIES = \
	python-ovos-plugin-manager \
	python-ovos-utils \
	python-quebra-frases \
	python-langcodes

$(eval $(python-package))

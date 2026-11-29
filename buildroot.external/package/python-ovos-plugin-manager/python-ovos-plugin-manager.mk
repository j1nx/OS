################################################################################
#
# python-ovos-plugin-manager
#
################################################################################

PYTHON_OVOS_PLUGIN_MANAGER_VERSION = 3.1.0a1
PYTHON_OVOS_PLUGIN_MANAGER_COMMIT = 1cc719779d5f6bcbfb1f8d01243e4b47156ad45e
PYTHON_OVOS_PLUGIN_MANAGER_SOURCE = ovos-plugin-manager-$(PYTHON_OVOS_PLUGIN_MANAGER_COMMIT).tar.gz
PYTHON_OVOS_PLUGIN_MANAGER_SITE = $(call github,OpenVoiceOS,ovos-plugin-manager,$(PYTHON_OVOS_PLUGIN_MANAGER_COMMIT))
PYTHON_OVOS_PLUGIN_MANAGER_SETUP_TYPE = setuptools
PYTHON_OVOS_PLUGIN_MANAGER_LICENSE = Apache-2.0
PYTHON_OVOS_PLUGIN_MANAGER_LICENSE_FILES = LICENSE
PYTHON_OVOS_PLUGIN_MANAGER_DEPENDENCIES = \
	python-ovos-utils \
	python-ovos-bus-client \
	python-ovos-config \
	python-ovos-spec-tools \
	python-combo-lock \
	python-requests \
	python-quebra-frases \
	python-setuptools \
	python-standard-aifc \
	python-audioop-lts \
	python-pydantic

$(eval $(python-package))

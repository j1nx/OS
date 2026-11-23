################################################################################
#
# python-ovos-plugin-manager
#
################################################################################

PYTHON_OVOS_PLUGIN_MANAGER_VERSION = 3.1.0a1
PYTHON_OVOS_PLUGIN_MANAGER_SOURCE = ovos_plugin_manager-$(PYTHON_OVOS_PLUGIN_MANAGER_VERSION).tar.gz
PYTHON_OVOS_PLUGIN_MANAGER_SITE = https://files.pythonhosted.org/packages/32/01/65ac248d6c8dd55c998fa1e61f3033b510907a8d55bf2d45424a78ce164d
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

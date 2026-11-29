################################################################################
#
# python-ovos-gui-api-client
#
################################################################################

PYTHON_OVOS_GUI_API_CLIENT_VERSION = 0.1.1a1
PYTHON_OVOS_GUI_API_CLIENT_COMMIT = 62271646aaf3b9d0536296dc5832deb9517c9e1e
PYTHON_OVOS_GUI_API_CLIENT_SOURCE = ovos-gui-api-client-$(PYTHON_OVOS_GUI_API_CLIENT_COMMIT).tar.gz
PYTHON_OVOS_GUI_API_CLIENT_SITE = $(call github,OpenVoiceOS,ovos-gui-api-client,$(PYTHON_OVOS_GUI_API_CLIENT_COMMIT))
PYTHON_OVOS_GUI_API_CLIENT_SETUP_TYPE = setuptools
PYTHON_OVOS_GUI_API_CLIENT_LICENSE = Apache-2.0
PYTHON_OVOS_GUI_API_CLIENT_LICENSE_FILES = LICENSE
PYTHON_OVOS_GUI_API_CLIENT_DEPENDENCIES = \
	python-ovos-config \
	python-ovos-utils \
	python-ovos-bus-client

$(eval $(python-package))

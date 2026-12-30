################################################################################
#
# python-ovos-bus-client
#
################################################################################

PYTHON_OVOS_BUS_CLIENT_VERSION = 2.12.7a3
PYTHON_OVOS_BUS_CLIENT_COMMIT = da1aa1f083d69715c5a370c9514aff0ef256099d
PYTHON_OVOS_BUS_CLIENT_SOURCE = ovos-bus-client-$(PYTHON_OVOS_BUS_CLIENT_COMMIT).tar.gz
PYTHON_OVOS_BUS_CLIENT_SITE = $(call github,OpenVoiceOS,ovos-bus-client,$(PYTHON_OVOS_BUS_CLIENT_COMMIT))
PYTHON_OVOS_BUS_CLIENT_SETUP_TYPE = setuptools
PYTHON_OVOS_BUS_CLIENT_LICENSE = Apache-2.0
PYTHON_OVOS_BUS_CLIENT_LICENSE_FILES = LICENSE
PYTHON_OVOS_BUS_CLIENT_DEPENDENCIES = \
        python-ovos-config \
        python-ovos-utils \
        python-ovos-spec-tools \
        python-websocket-client \
        python-pyee

$(eval $(python-package))

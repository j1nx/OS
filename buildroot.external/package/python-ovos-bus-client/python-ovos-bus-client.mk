################################################################################
#
# python-ovos-bus-client
#
################################################################################

PYTHON_OVOS_BUS_CLIENT_VERSION = 2.11.29a1
PYTHON_OVOS_BUS_CLIENT_SOURCE = ovos_bus_client-$(PYTHON_OVOS_BUS_CLIENT_VERSION).tar.gz
PYTHON_OVOS_BUS_CLIENT_SITE = https://files.pythonhosted.org/packages/6d/9e/e31d51aa7defaac9820b56f76a369d88949f71fa88c3f3900f09002722d5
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

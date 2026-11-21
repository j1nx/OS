################################################################################
#
# python-ovos-messagebus
#
################################################################################

PYTHON_OVOS_MESSAGEBUS_VERSION = 0.2.1a6
PYTHON_OVOS_MESSAGEBUS_SOURCE = ovos_messagebus-$(PYTHON_OVOS_MESSAGEBUS_VERSION).tar.gz
PYTHON_OVOS_MESSAGEBUS_SITE = https://files.pythonhosted.org/packages/68/70/053198a35271e9b768e13c58311d331268fb8308c049e802a2b60ad7ad6d
PYTHON_OVOS_MESSAGEBUS_SETUP_TYPE = setuptools
PYTHON_OVOS_MESSAGEBUS_LICENSE = Apache-2.0
PYTHON_OVOS_MESSAGEBUS_LICENSE_FILES = LICENSE
PYTHON_OVOS_MESSAGEBUS_DEPENDENCIES = \
        python-tornado \
        python-ovos-bus-client \
        python-ovos-utils \
        python-ovos-config

$(eval $(python-package))

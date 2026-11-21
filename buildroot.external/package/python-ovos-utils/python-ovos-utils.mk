################################################################################
#
# python-ovos-utils
#
################################################################################

PYTHON_OVOS_UTILS_VERSION = 0.15.7a2
PYTHON_OVOS_UTILS_SOURCE = ovos_utils-$(PYTHON_OVOS_UTILS_VERSION).tar.gz
PYTHON_OVOS_UTILS_SITE = https://files.pythonhosted.org/packages/e9/4b/0d2e5108fbceba35e47b191843c80ad065cf69ca96e7c8274bb24a1ad55e
PYTHON_OVOS_UTILS_SETUP_TYPE = setuptools
PYTHON_OVOS_UTILS_LICENSE = Apache-2.0
PYTHON_OVOS_UTILS_LICENSE_FILES = LICENSE
PYTHON_OVOS_UTILS_DEPENDENCIES = \
        python-pexpect \
        python-requests \
        python-json-database \
        python-kthread \
        python-watchdog \
        python-pyee \
        python-combo-lock \
        python-rich-click \
        python-rich \
        python-dateutil \
        python-ovos-spec-tools

$(eval $(python-package))

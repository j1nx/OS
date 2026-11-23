################################################################################
#
# python-ovos-utils
#
################################################################################

PYTHON_OVOS_UTILS_VERSION = 0.15.7a3
PYTHON_OVOS_UTILS_COMMIT = 7c1ffd9d2b32bf86eaa8e34557fda4cdedfe712d
PYTHON_OVOS_UTILS_SOURCE = ovos-utils-$(PYTHON_OVOS_UTILS_COMMIT).tar.gz
PYTHON_OVOS_UTILS_SITE = $(call github,OpenVoiceOS,ovos-utils,$(PYTHON_OVOS_UTILS_COMMIT))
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

################################################################################
#
# python-combo-lock
#
################################################################################

# Upstream v0.3.1 tag:
# e06175bce84b846355adb2081ee70a872f12df17

PYTHON_COMBO_LOCK_VERSION = 0.3.1
PYTHON_COMBO_LOCK_SOURCE = combo_lock-$(PYTHON_COMBO_LOCK_VERSION).tar.gz
PYTHON_COMBO_LOCK_SITE = https://files.pythonhosted.org/packages/e8/a5/fcf51431606ee64436aeef7f07afeb250ae2b2ad9cd30f2ff7a2de9e667b
PYTHON_COMBO_LOCK_SETUP_TYPE = setuptools
PYTHON_COMBO_LOCK_LICENSE = Apache-2.0
PYTHON_COMBO_LOCK_LICENSE_FILES = LICENSE.md
PYTHON_COMBO_LOCK_DEPENDENCIES = python-filelock

$(eval $(python-package))

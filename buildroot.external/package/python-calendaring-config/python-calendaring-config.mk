################################################################################
#
# python-calendaring-config
#
################################################################################

PYTHON_CALENDARING_CONFIG_VERSION = 0.5.0
PYTHON_CALENDARING_CONFIG_SOURCE = calendaring_config-$(PYTHON_CALENDARING_CONFIG_VERSION).tar.gz
PYTHON_CALENDARING_CONFIG_SITE = https://files.pythonhosted.org/packages/7c/ce/bd49e6a64ade7fa09d872eea80601281b1b4167b737ceb0de2b16d29b329
PYTHON_CALENDARING_CONFIG_SETUP_TYPE = hatch
PYTHON_CALENDARING_CONFIG_LICENSE = GPL-3.0-or-later OR Apache-2.0
PYTHON_CALENDARING_CONFIG_LICENSE_FILES = COPYING.GPL COPYING.APACHE
PYTHON_CALENDARING_CONFIG_DEPENDENCIES = \
	host-python-hatch-vcs \
	python-pyyaml

$(eval $(python-package))

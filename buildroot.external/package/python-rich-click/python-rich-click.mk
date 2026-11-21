################################################################################
#
# python-rich-click
#
################################################################################

PYTHON_RICH_CLICK_VERSION = 1.9.9
PYTHON_RICH_CLICK_SOURCE = rich_click-$(PYTHON_RICH_CLICK_VERSION).tar.gz
PYTHON_RICH_CLICK_SITE = https://files.pythonhosted.org/packages/96/3e/5688fdd83aea416de336582a274f2bc8236b5c261b04c11e17bc262786ad
PYTHON_RICH_CLICK_SETUP_TYPE = setuptools
PYTHON_RICH_CLICK_LICENSE = MIT
PYTHON_RICH_CLICK_LICENSE_FILES = LICENSE
PYTHON_RICH_CLICK_DEPENDENCIES = \
        python-click \
        python-rich

$(eval $(python-package))

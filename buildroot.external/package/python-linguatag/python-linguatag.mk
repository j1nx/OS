################################################################################
#
# python-linguatag
#
################################################################################

PYTHON_LINGUATAG_VERSION = 0.1.5a1
PYTHON_LINGUATAG_SOURCE = linguatag-$(PYTHON_LINGUATAG_VERSION).tar.gz
PYTHON_LINGUATAG_SITE = https://files.pythonhosted.org/packages/cc/17/72aa5efb5f9c198d0a82f9d5c5e8d87d4fa6be93e797efc59e2c99c6d762
PYTHON_LINGUATAG_SETUP_TYPE = setuptools
PYTHON_LINGUATAG_LICENSE = Apache-2.0
PYTHON_LINGUATAG_LICENSE_FILES = LICENSE

$(eval $(python-package))

################################################################################
#
# python-linguatag
#
################################################################################

PYTHON_LINGUATAG_VERSION = 0.13.1a1
PYTHON_LINGUATAG_SOURCE = linguatag-$(PYTHON_LINGUATAG_VERSION).tar.gz
PYTHON_LINGUATAG_SITE = https://files.pythonhosted.org/packages/3f/15/29ec43c17ee8b428605732593a3f84efddda4ad97282a296459d1874f5d2
PYTHON_LINGUATAG_SETUP_TYPE = setuptools
PYTHON_LINGUATAG_LICENSE = Apache-2.0
PYTHON_LINGUATAG_LICENSE_FILES = LICENSE

$(eval $(python-package))

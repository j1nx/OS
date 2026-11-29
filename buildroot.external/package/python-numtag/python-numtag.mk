################################################################################
#
# python-numtag
#
################################################################################

PYTHON_NUMTAG_VERSION = 0.50.0a1
PYTHON_NUMTAG_SOURCE = numtag-$(PYTHON_NUMTAG_VERSION).tar.gz
PYTHON_NUMTAG_SITE = https://files.pythonhosted.org/packages/de/61/594dcca1ebd81138923747ca3076d75914a39e1e6c6e51b90710229f48ba
PYTHON_NUMTAG_SETUP_TYPE = setuptools
PYTHON_NUMTAG_LICENSE = Apache-2.0
PYTHON_NUMTAG_LICENSE_FILES = LICENSE LICENSE-CLDR
PYTHON_NUMTAG_DEPENDENCIES = python-linguatag

$(eval $(python-package))

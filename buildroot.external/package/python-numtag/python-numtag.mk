################################################################################
#
# python-numtag
#
################################################################################

PYTHON_NUMTAG_VERSION = 0.50.2a1
PYTHON_NUMTAG_COMMIT = 32c7da55d622f585b5b045981668cf0804830e2d
PYTHON_NUMTAG_SOURCE = numtag-$(PYTHON_NUMTAG_COMMIT).tar.gz
PYTHON_NUMTAG_SITE = $(call github,TigreGotico,numtag,$(PYTHON_NUMTAG_COMMIT))
PYTHON_NUMTAG_SETUP_TYPE = setuptools
PYTHON_NUMTAG_LICENSE = Apache-2.0
PYTHON_NUMTAG_LICENSE_FILES = LICENSE LICENSE-CLDR
PYTHON_NUMTAG_DEPENDENCIES = python-linguatag

$(eval $(python-package))

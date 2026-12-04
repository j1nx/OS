################################################################################
#
# python-numtag
#
################################################################################

PYTHON_NUMTAG_VERSION = 1.0.1a1
PYTHON_NUMTAG_COMMIT = e6ba5605386f085376cad9393665fdcc6f70f6ec
PYTHON_NUMTAG_SOURCE = numtag-$(PYTHON_NUMTAG_COMMIT).tar.gz
PYTHON_NUMTAG_SITE = $(call github,TigreGotico,numtag,$(PYTHON_NUMTAG_COMMIT))
PYTHON_NUMTAG_SETUP_TYPE = setuptools
PYTHON_NUMTAG_LICENSE = Apache-2.0
PYTHON_NUMTAG_LICENSE_FILES = LICENSE LICENSE-CLDR
PYTHON_NUMTAG_DEPENDENCIES = python-linguatag

$(eval $(python-package))

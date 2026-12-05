################################################################################
#
# python-numtag
#
################################################################################

PYTHON_NUMTAG_VERSION = 1.16.3a1
PYTHON_NUMTAG_COMMIT = a8f155579b0e57afb1d27e5294eb4b3fd20538b2
PYTHON_NUMTAG_SOURCE = numtag-$(PYTHON_NUMTAG_COMMIT).tar.gz
PYTHON_NUMTAG_SITE = $(call github,TigreGotico,numtag,$(PYTHON_NUMTAG_COMMIT))
PYTHON_NUMTAG_SETUP_TYPE = setuptools
PYTHON_NUMTAG_LICENSE = Apache-2.0
PYTHON_NUMTAG_LICENSE_FILES = LICENSE LICENSE-CLDR
PYTHON_NUMTAG_DEPENDENCIES = python-linguatag

$(eval $(python-package))

################################################################################
#
# python-dateparser
#
################################################################################

PYTHON_DATEPARSER_VERSION = 1.5.1
PYTHON_DATEPARSER_COMMIT = 51405bfb5f453ff570add0245c131ae5f162682b
PYTHON_DATEPARSER_SOURCE = dateparser-$(PYTHON_DATEPARSER_COMMIT).tar.gz
PYTHON_DATEPARSER_SITE = $(call github,scrapinghub,dateparser,$(PYTHON_DATEPARSER_COMMIT))
PYTHON_DATEPARSER_SETUP_TYPE = setuptools
PYTHON_DATEPARSER_LICENSE = BSD-3-Clause
PYTHON_DATEPARSER_LICENSE_FILES = LICENSE
PYTHON_DATEPARSER_DEPENDENCIES = \
	python-dateutil \
	python-pytz \
	python-regex \
	python-tzlocal

$(eval $(python-package))

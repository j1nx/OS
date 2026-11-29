################################################################################
#
# python-unicode-rbnf
#
################################################################################

PYTHON_UNICODE_RBNF_VERSION = 2.5.1
PYTHON_UNICODE_RBNF_SOURCE = unicode_rbnf-$(PYTHON_UNICODE_RBNF_VERSION).tar.gz
PYTHON_UNICODE_RBNF_SITE = https://files.pythonhosted.org/packages/a7/a8/7fae3c3afa43a11d50a103eac8c849d5ed94fcb8c2524baefe4a0d210d18
PYTHON_UNICODE_RBNF_SETUP_TYPE = setuptools
PYTHON_UNICODE_RBNF_LICENSE = MIT
PYTHON_UNICODE_RBNF_LICENSE_FILES = LICENSE.md

$(eval $(python-package))

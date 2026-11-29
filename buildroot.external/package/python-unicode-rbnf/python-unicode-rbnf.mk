################################################################################
#
# python-unicode-rbnf
#
################################################################################

PYTHON_UNICODE_RBNF_VERSION = 2.4.1
PYTHON_UNICODE_RBNF_SOURCE = unicode_rbnf-$(PYTHON_UNICODE_RBNF_VERSION).tar.gz
PYTHON_UNICODE_RBNF_SITE = https://files.pythonhosted.org/packages/source/u/unicode-rbnf
PYTHON_UNICODE_RBNF_SETUP_TYPE = setuptools
PYTHON_UNICODE_RBNF_LICENSE = MIT
PYTHON_UNICODE_RBNF_LICENSE_FILES = LICENSE.md

$(eval $(python-package))

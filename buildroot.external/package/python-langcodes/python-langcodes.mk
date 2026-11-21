################################################################################
#
# python-langcodes
#
################################################################################

PYTHON_LANGCODES_VERSION = 3.5.1
PYTHON_LANGCODES_SOURCE = langcodes-$(PYTHON_LANGCODES_VERSION).tar.gz
PYTHON_LANGCODES_SITE = https://files.pythonhosted.org/packages/a9/75/f9edc5d72945019312f359e69ded9f82392a81d49c5051ed3209b100c0d2
PYTHON_LANGCODES_SETUP_TYPE = pep517
PYTHON_LANGCODES_LICENSE = MIT
PYTHON_LANGCODES_LICENSE_FILES = LICENSE.txt
PYTHON_LANGCODES_DEPENDENCIES = host-python-setuptools-scm

$(eval $(python-package))

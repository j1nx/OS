################################################################################
#
# python-simplematch
#
################################################################################

PYTHON_SIMPLEMATCH_VERSION = 1.4
PYTHON_SIMPLEMATCH_SOURCE = simplematch-$(PYTHON_SIMPLEMATCH_VERSION).tar.gz
PYTHON_SIMPLEMATCH_SITE = https://files.pythonhosted.org/packages/d4/c5/209aa49f6c366f5b1d80e9eef2f75270079df3c9dec4658e0716e4bcd6ab
PYTHON_SIMPLEMATCH_SETUP_TYPE = poetry
PYTHON_SIMPLEMATCH_LICENSE = MIT
PYTHON_SIMPLEMATCH_LICENSE_FILES = LICENSE.txt

$(eval $(python-package))

################################################################################
#
# python-simplematch
#
################################################################################

PYTHON_SIMPLEMATCH_VERSION = 1.4
PYTHON_SIMPLEMATCH_SOURCE = simplematch-$(PYTHON_SIMPLEMATCH_VERSION).tar.gz
PYTHON_SIMPLEMATCH_SITE = https://files.pythonhosted.org/packages/source/s/simplematch
PYTHON_SIMPLEMATCH_SETUP_TYPE = poetry
PYTHON_SIMPLEMATCH_LICENSE = MIT
PYTHON_SIMPLEMATCH_LICENSE_FILES = LICENSE

$(eval $(python-package))

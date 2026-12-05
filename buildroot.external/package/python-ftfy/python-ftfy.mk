################################################################################
#
# python-ftfy
#
################################################################################

PYTHON_FTFY_VERSION = 6.3.1
PYTHON_FTFY_SOURCE = ftfy-$(PYTHON_FTFY_VERSION).tar.gz
PYTHON_FTFY_SITE = https://files.pythonhosted.org/packages/a5/d3/8650919bc3c7c6e90ee3fa7fd618bf373cbbe55dff043bd67353dbb20cd8
PYTHON_FTFY_SETUP_TYPE = hatch
PYTHON_FTFY_LICENSE = Apache-2.0
PYTHON_FTFY_LICENSE_FILES = LICENSE.txt
PYTHON_FTFY_DEPENDENCIES = python-wcwidth

$(eval $(python-package))

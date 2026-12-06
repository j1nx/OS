################################################################################
#
# python-wassima
#
################################################################################

PYTHON_WASSIMA_VERSION = 2.1.5
PYTHON_WASSIMA_SOURCE = wassima-$(PYTHON_WASSIMA_VERSION).tar.gz
PYTHON_WASSIMA_SITE = https://files.pythonhosted.org/packages/5c/8e/9167e3e39e921833d35119849422cfbbba68c90ad0723c2a9c7965303195
PYTHON_WASSIMA_SETUP_TYPE = hatch
PYTHON_WASSIMA_LICENSE = MIT
PYTHON_WASSIMA_LICENSE_FILES = LICENSE

$(eval $(python-package))

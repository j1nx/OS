################################################################################
#
# python-urllib3-future
#
################################################################################

PYTHON_URLLIB3_FUTURE_VERSION = 2.25.909
PYTHON_URLLIB3_FUTURE_SOURCE = urllib3_future-$(PYTHON_URLLIB3_FUTURE_VERSION).tar.gz
PYTHON_URLLIB3_FUTURE_SITE = https://files.pythonhosted.org/packages/4e/16/c2d71fcbd58b399f9ef491c41bca99ff828a4710686a7f36a9ff68fc6b5b
PYTHON_URLLIB3_FUTURE_SETUP_TYPE = hatch
PYTHON_URLLIB3_FUTURE_ENV += URLLIB3_NO_OVERRIDE=1
PYTHON_URLLIB3_FUTURE_LICENSE = MIT
PYTHON_URLLIB3_FUTURE_LICENSE_FILES = LICENSE.txt

$(eval $(python-package))

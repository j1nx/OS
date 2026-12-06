################################################################################
#
# python-niquests
#
################################################################################

PYTHON_NIQUESTS_VERSION = 3.21.3
PYTHON_NIQUESTS_SOURCE = niquests-$(PYTHON_NIQUESTS_VERSION).tar.gz
PYTHON_NIQUESTS_SITE = https://files.pythonhosted.org/packages/0b/e1/e73e2cdb3374e7b442d708de6f87555f00faa4fdb3e347d5ae6df66d472a
PYTHON_NIQUESTS_SETUP_TYPE = hatch
PYTHON_NIQUESTS_DEPENDENCIES = python-charset-normalizer python-urllib3-future python-wassima
PYTHON_NIQUESTS_LICENSE = Apache-2.0
PYTHON_NIQUESTS_LICENSE_FILES = LICENSE

$(eval $(python-package))

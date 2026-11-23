################################################################################
#
# python-standard-aifc
#
################################################################################

PYTHON_STANDARD_AIFC_VERSION = 3.13.0
PYTHON_STANDARD_AIFC_SOURCE = standard_aifc-$(PYTHON_STANDARD_AIFC_VERSION).tar.gz
PYTHON_STANDARD_AIFC_SITE = https://files.pythonhosted.org/packages/c4/53/6050dc3dde1671eb3db592c13b55a8005e5040131f7509cef0215212cb84
PYTHON_STANDARD_AIFC_SETUP_TYPE = setuptools
PYTHON_STANDARD_AIFC_LICENSE = PSF-2.0
PYTHON_STANDARD_AIFC_LICENSE_FILES = LICENSE
PYTHON_STANDARD_AIFC_DEPENDENCIES = \
	python-standard-chunk \
	python-audioop-lts

$(eval $(python-package))

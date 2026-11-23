################################################################################
#
# python-audioop-lts
#
################################################################################

PYTHON_AUDIOOP_LTS_VERSION = 0.2.2
PYTHON_AUDIOOP_LTS_SOURCE = audioop_lts-$(PYTHON_AUDIOOP_LTS_VERSION).tar.gz
PYTHON_AUDIOOP_LTS_SITE = https://files.pythonhosted.org/packages/38/53/946db57842a50b2da2e0c1e34bd37f36f5aadba1a929a3971c5d7841dbca
PYTHON_AUDIOOP_LTS_SETUP_TYPE = setuptools
PYTHON_AUDIOOP_LTS_LICENSE = PSF-2.0
PYTHON_AUDIOOP_LTS_LICENSE_FILES = LICENSE

$(eval $(python-package))

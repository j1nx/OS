################################################################################
#
# python-standard-chunk
#
################################################################################

PYTHON_STANDARD_CHUNK_VERSION = 3.13.0
PYTHON_STANDARD_CHUNK_SOURCE = standard_chunk-$(PYTHON_STANDARD_CHUNK_VERSION).tar.gz
PYTHON_STANDARD_CHUNK_SITE = https://files.pythonhosted.org/packages/43/06/ce1bb165c1f111c7d23a1ad17204d67224baa69725bb6857a264db61beaf
PYTHON_STANDARD_CHUNK_SETUP_TYPE = setuptools
PYTHON_STANDARD_CHUNK_LICENSE = PSF-2.0
PYTHON_STANDARD_CHUNK_LICENSE_FILES = LICENSE

$(eval $(python-package))

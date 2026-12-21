################################################################################
#
# python-timezonefinder
#
################################################################################

PYTHON_TIMEZONEFINDER_VERSION = 9.2.0
PYTHON_TIMEZONEFINDER_SOURCE = timezonefinder-$(PYTHON_TIMEZONEFINDER_VERSION).tar.gz
PYTHON_TIMEZONEFINDER_SITE = https://files.pythonhosted.org/packages/ab/18/0c54c79fa61c6d0ac337d60066c7aa35049272c36a972e6f8d4abc5186a4

PYTHON_TIMEZONEFINDER_SETUP_TYPE = setuptools

PYTHON_TIMEZONEFINDER_DEPENDENCIES = \
	host-python-cffi \
	python-cffi \
	python-flatbuffers \
	python-numpy \
	python-timezonefinder-data

PYTHON_TIMEZONEFINDER_LICENSE = MIT
PYTHON_TIMEZONEFINDER_LICENSE_FILES = LICENSE

$(eval $(python-package))

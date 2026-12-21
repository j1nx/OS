################################################################################
#
# python-timezonefinder-data
#
################################################################################

PYTHON_TIMEZONEFINDER_DATA_VERSION = 4.2026.6
PYTHON_TIMEZONEFINDER_DATA_SOURCE = timezonefinder_data-$(PYTHON_TIMEZONEFINDER_DATA_VERSION)-py3-none-any.whl
PYTHON_TIMEZONEFINDER_DATA_SITE = https://files.pythonhosted.org/packages/d1/3a/11646d57c8f2d1651ff39cc825f2c8bf6566028f3098576ce5dc4c61ee82

PYTHON_TIMEZONEFINDER_DATA_LICENSE = ODbL-1.0
PYTHON_TIMEZONEFINDER_DATA_LICENSE_FILES = timezonefinder_data-$(PYTHON_TIMEZONEFINDER_DATA_VERSION).dist-info/licenses/DATA_LICENSE

PYTHON_TIMEZONEFINDER_DATA_DEPENDENCIES = python3

# PyPI publishes this distribution as a wheel only.
# Extract the wheel directly; it is a ZIP archive.
define PYTHON_TIMEZONEFINDER_DATA_EXTRACT_CMDS
	$(UNZIP) $(PYTHON_TIMEZONEFINDER_DATA_DL_DIR)/$(PYTHON_TIMEZONEFINDER_DATA_SOURCE) -d $(@D)
endef

PYTHON_TIMEZONEFINDER_DATA_SITE_PACKAGES = \
	$(TARGET_DIR)/usr/lib/python$(PYTHON3_VERSION_MAJOR)/site-packages

define PYTHON_TIMEZONEFINDER_DATA_INSTALL_TARGET_CMDS
	$(INSTALL) -d $(PYTHON_TIMEZONEFINDER_DATA_SITE_PACKAGES)
	cp -a $(@D)/timezonefinder_data \
		$(PYTHON_TIMEZONEFINDER_DATA_SITE_PACKAGES)/
	cp -a $(@D)/timezonefinder_data-4.2026.6.dist-info \
		$(PYTHON_TIMEZONEFINDER_DATA_SITE_PACKAGES)/
endef

$(eval $(generic-package))

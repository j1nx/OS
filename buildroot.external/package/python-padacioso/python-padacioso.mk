################################################################################
#
# python-padacioso
#
################################################################################

PYTHON_PADACIOSO_VERSION = 2.5.4a1
PYTHON_PADACIOSO_COMMIT = 27f11c2b0c528fb50a9be41989100446b5bb2264
PYTHON_PADACIOSO_SOURCE = padacioso-$(PYTHON_PADACIOSO_COMMIT).tar.gz
PYTHON_PADACIOSO_SITE = $(call github,OpenVoiceOS,padacioso,$(PYTHON_PADACIOSO_COMMIT))
PYTHON_PADACIOSO_SETUP_TYPE = setuptools
PYTHON_PADACIOSO_LICENSE = Apache-2.0
PYTHON_PADACIOSO_LICENSE_FILES = LICENSE.md
PYTHON_PADACIOSO_DEPENDENCIES = \
	python-simplematch \
	python-ovos-spec-tools \
	python-ovos-utils

$(eval $(python-package))

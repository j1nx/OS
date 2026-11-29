################################################################################
#
# python-padacioso
#
################################################################################

PYTHON_PADACIOSO_VERSION = 2.5.4a1
PYTHON_PADACIOSO_SOURCE = padacioso-$(PYTHON_PADACIOSO_VERSION).tar.gz
PYTHON_PADACIOSO_SITE = https://files.pythonhosted.org/packages/52/19/2a3dd633ae5ee62f2973d0b83bfd77cc9f0f88988383201ba56daf76d344
PYTHON_PADACIOSO_SETUP_TYPE = setuptools
PYTHON_PADACIOSO_LICENSE = Apache-2.0
PYTHON_PADACIOSO_LICENSE_FILES = LICENSE.md
PYTHON_PADACIOSO_DEPENDENCIES = \
	python-simplematch \
	python-ovos-spec-tools \
	python-ovos-utils

$(eval $(python-package))

################################################################################
#
# python-ovos-workshop
#
################################################################################

PYTHON_OVOS_WORKSHOP_VERSION = 9.10.1a1
PYTHON_OVOS_WORKSHOP_COMMIT = 984c567e1467d9217da81ca11d56db66c437ef11
PYTHON_OVOS_WORKSHOP_SOURCE = ovos-workshop-$(PYTHON_OVOS_WORKSHOP_COMMIT).tar.gz
PYTHON_OVOS_WORKSHOP_SITE = $(call github,OpenVoiceOS,ovos-workshop,$(PYTHON_OVOS_WORKSHOP_COMMIT))
PYTHON_OVOS_WORKSHOP_SETUP_TYPE = setuptools
PYTHON_OVOS_WORKSHOP_LICENSE = Apache-2.0
PYTHON_OVOS_WORKSHOP_LICENSE_FILES = LICENSE
PYTHON_OVOS_WORKSHOP_DEPENDENCIES = \
	python-ovos-utils \
	python-ovos-bus-client \
	python-ovos-gui-api-client \
	python-ovos-config \
	python-ovos-spec-tools \
	python-ovos-yes-no-plugin \
	python-ovos-option-matcher-fuzzy-plugin \
	python-ovos-number-parser \
	python-ovos-plugin-manager \
	python-rapidfuzz \
	python-langcodes \
	python-padacioso

$(eval $(python-package))

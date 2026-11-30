################################################################################
#
# python-ovos-core
#
################################################################################

PYTHON_OVOS_CORE_VERSION = 3.7.5a4
PYTHON_OVOS_CORE_COMMIT = a83f1eed25307c917e9c82e7725cb872bcc9a48e
PYTHON_OVOS_CORE_SOURCE = ovos-core-$(PYTHON_OVOS_CORE_COMMIT).tar.gz
PYTHON_OVOS_CORE_SITE = $(call github,OpenVoiceOS,ovos-core,$(PYTHON_OVOS_CORE_COMMIT))
PYTHON_OVOS_CORE_SETUP_TYPE = setuptools
PYTHON_OVOS_CORE_LICENSE = Apache-2.0
PYTHON_OVOS_CORE_LICENSE_FILES = LICENSE
PYTHON_OVOS_CORE_DEPENDENCIES = \
	python-requests \
	python-packaging \
	python-dateutil \
	python-combo-lock \
	python-ovos-utils \
	python-ovos-bus-client \
	python-ovos-plugin-manager \
	python-ovos-config \
	python-ovos-workshop \
	python-rapidfuzz \
	python-ovos-spec-tools \
	python-langcodes

$(eval $(python-package))

################################################################################
#
# python-ovos-skill-personal
#
################################################################################

PYTHON_OVOS_SKILL_PERSONAL_VERSION = 1.1.0a1
PYTHON_OVOS_SKILL_PERSONAL_COMMIT = e9a8ef36ae4b52ec64ea77c9bc8c68c596abc89a
PYTHON_OVOS_SKILL_PERSONAL_SOURCE = ovos-skill-personal-$(PYTHON_OVOS_SKILL_PERSONAL_COMMIT).tar.gz
PYTHON_OVOS_SKILL_PERSONAL_SITE = $(call github,OpenVoiceOS,ovos-skill-personal,$(PYTHON_OVOS_SKILL_PERSONAL_COMMIT))

PYTHON_OVOS_SKILL_PERSONAL_SETUP_TYPE = setuptools

PYTHON_OVOS_SKILL_PERSONAL_LICENSE = Apache-2.0
PYTHON_OVOS_SKILL_PERSONAL_LICENSE_FILES = LICENSE

PYTHON_OVOS_SKILL_PERSONAL_DEPENDENCIES = \
	python-ovos-utils \
	python-ovos-workshop \
	python-ovos-bus-client

$(eval $(python-package))

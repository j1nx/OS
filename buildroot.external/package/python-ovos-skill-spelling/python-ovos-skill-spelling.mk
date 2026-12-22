################################################################################
#
# python-ovos-skill-spelling
#
################################################################################

PYTHON_OVOS_SKILL_SPELLING_VERSION = 0.13.2a2
PYTHON_OVOS_SKILL_SPELLING_COMMIT = 5fd6f06f073c66e5890a6f16dba070285c9614a5
PYTHON_OVOS_SKILL_SPELLING_SOURCE = ovos-skill-spelling-$(PYTHON_OVOS_SKILL_SPELLING_COMMIT).tar.gz
PYTHON_OVOS_SKILL_SPELLING_SITE = $(call github,OpenVoiceOS,ovos-skill-spelling,$(PYTHON_OVOS_SKILL_SPELLING_COMMIT))

PYTHON_OVOS_SKILL_SPELLING_SETUP_TYPE = setuptools

PYTHON_OVOS_SKILL_SPELLING_LICENSE = Apache-2.0
PYTHON_OVOS_SKILL_SPELLING_LICENSE_FILES = LICENSE

PYTHON_OVOS_SKILL_SPELLING_DEPENDENCIES = \
	python-keyword-template-matcher \
	python-ovos-plugin-manager \
	python-ovos-utils \
	python-ovos-workshop

$(eval $(python-package))

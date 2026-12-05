################################################################################
#
# python-ovos-skill-fallback-unknown
#
################################################################################

PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_VERSION = 0.3.2a1
PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_COMMIT = 479ae3a9aa43ff879e8725137c9b3831dc12fe2b
PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_SOURCE = ovos-skill-fallback-unknown-$(PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_COMMIT).tar.gz
PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_SITE = $(call github,OpenVoiceOS,ovos-skill-fallback-unknown,$(PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_COMMIT))
PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_SETUP_TYPE = setuptools
PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_LICENSE = Apache-2.0
PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_LICENSE_FILES = LICENSE
PYTHON_OVOS_SKILL_FALLBACK_UNKNOWN_DEPENDENCIES = \
	python-ovos-workshop

$(eval $(python-package))

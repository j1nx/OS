################################################################################
#
# python-ovos-skill-diagnostics
#
################################################################################

PYTHON_OVOS_SKILL_DIAGNOSTICS_VERSION = 0.5.1a2
PYTHON_OVOS_SKILL_DIAGNOSTICS_COMMIT = 406fa81f7ca348e30c5ac60d7f69c0b4546c212c
PYTHON_OVOS_SKILL_DIAGNOSTICS_SOURCE = ovos-skill-diagnostics-$(PYTHON_OVOS_SKILL_DIAGNOSTICS_COMMIT).tar.gz
PYTHON_OVOS_SKILL_DIAGNOSTICS_SITE = $(call github,OpenVoiceOS,ovos-skill-diagnostics,$(PYTHON_OVOS_SKILL_DIAGNOSTICS_COMMIT))

PYTHON_OVOS_SKILL_DIAGNOSTICS_SETUP_TYPE = setuptools

PYTHON_OVOS_SKILL_DIAGNOSTICS_LICENSE = Apache-2.0
PYTHON_OVOS_SKILL_DIAGNOSTICS_LICENSE_FILES = LICENSE

PYTHON_OVOS_SKILL_DIAGNOSTICS_DEPENDENCIES = \
    python-ovos-core \
    python-ovos-config \
    python-ovos-workshop \
    python-ovos-lang-parser \
    python-ovos-date-parser \
    python-ovos-number-parser \
    python-numtag \
    python-psutil

$(eval $(python-package))

################################################################################
#
# python-ovos-skill-parrot
#
################################################################################

PYTHON_OVOS_SKILL_PARROT_VERSION = 0.11.3a1
PYTHON_OVOS_SKILL_PARROT_COMMIT = 20a4d3b797f217854a80c047ca72eea320b38773
PYTHON_OVOS_SKILL_PARROT_SOURCE = ovos-skill-parrot-$(PYTHON_OVOS_SKILL_PARROT_COMMIT).tar.gz
PYTHON_OVOS_SKILL_PARROT_SITE = $(call github,OpenVoiceOS,ovos-skill-parrot,$(PYTHON_OVOS_SKILL_PARROT_COMMIT))

PYTHON_OVOS_SKILL_PARROT_SETUP_TYPE = setuptools

PYTHON_OVOS_SKILL_PARROT_LICENSE = Apache-2.0
PYTHON_OVOS_SKILL_PARROT_LICENSE_FILES = LICENSE

PYTHON_OVOS_SKILL_PARROT_DEPENDENCIES = \
    python-ovos-bus-client \
    python-ovos-workshop

$(eval $(python-package))

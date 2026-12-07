################################################################################
#
# python-ovos-skill-alerts
#
################################################################################

PYTHON_OVOS_SKILL_ALERTS_VERSION = 0.13.5a1
PYTHON_OVOS_SKILL_ALERTS_COMMIT = 2a087d92ac1b162b6910b94c0df0844ffa928d94
PYTHON_OVOS_SKILL_ALERTS_SOURCE = ovos-skill-alerts-$(PYTHON_OVOS_SKILL_ALERTS_COMMIT).tar.gz
PYTHON_OVOS_SKILL_ALERTS_SITE = $(call github,OpenVoiceOS,ovos-skill-alerts,$(PYTHON_OVOS_SKILL_ALERTS_COMMIT))

PYTHON_OVOS_SKILL_ALERTS_SETUP_TYPE = setuptools

PYTHON_OVOS_SKILL_ALERTS_LICENSE = BSD-3-Clause
PYTHON_OVOS_SKILL_ALERTS_LICENSE_FILES = LICENSE.md

PYTHON_OVOS_SKILL_ALERTS_DEPENDENCIES = \
	python-json-database \
	python-combo-lock \
	python-ovos-utils \
	python-ovos-bus-client \
	python-ovos-workshop \
	python-caldav \
	python-icalendar \
	python-ovos-utterance-normalizer \
	python-ovos-number-parser \
	python-ovos-date-parser \
	python-chronologia \
	python-numtag \
	python-langcodes \
	python-ovos-spec-tools

$(eval $(python-package))

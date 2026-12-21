################################################################################
#
# python-ovos-skill-date-time
#
################################################################################

PYTHON_OVOS_SKILL_DATE_TIME_VERSION = 1.13.4a1
PYTHON_OVOS_SKILL_DATE_TIME_COMMIT = 9256183e4d04551dcacfda6460dcf3d490c2e135
PYTHON_OVOS_SKILL_DATE_TIME_SOURCE = ovos-skill-date-time-$(PYTHON_OVOS_SKILL_DATE_TIME_COMMIT).tar.gz
PYTHON_OVOS_SKILL_DATE_TIME_SITE = $(call github,OpenVoiceOS,ovos-skill-date-time,$(PYTHON_OVOS_SKILL_DATE_TIME_COMMIT))

PYTHON_OVOS_SKILL_DATE_TIME_SETUP_TYPE = setuptools

PYTHON_OVOS_SKILL_DATE_TIME_LICENSE = Apache-2.0
PYTHON_OVOS_SKILL_DATE_TIME_LICENSE_FILES = LICENSE NOTICE

PYTHON_OVOS_SKILL_DATE_TIME_DEPENDENCIES = \
	python-pytz \
	python-tzlocal \
	python-timezonefinder \
	python-geocoder \
	python-ovos-utils \
	python-ovos-workshop \
	python-ovos-bus-client \
	python-ovos-date-parser \
	python-chronologia \
	python-ovos-utterance-normalizer \
	python-ovos-spec-tools \
	tzdata

$(eval $(python-package))

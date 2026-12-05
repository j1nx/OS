################################################################################
#
# python-ovos-date-parser
#
################################################################################

PYTHON_OVOS_DATE_PARSER_VERSION = 0.44.0a1
PYTHON_OVOS_DATE_PARSER_COMMIT = 80b66dce6f4334ad83b088d9cfe3292ac5b43401
PYTHON_OVOS_DATE_PARSER_SOURCE = ovos-date-parser-$(PYTHON_OVOS_DATE_PARSER_COMMIT).tar.gz
PYTHON_OVOS_DATE_PARSER_SITE = $(call github,OpenVoiceOS,ovos-date-parser,$(PYTHON_OVOS_DATE_PARSER_COMMIT))
PYTHON_OVOS_DATE_PARSER_SETUP_TYPE = setuptools
PYTHON_OVOS_DATE_PARSER_LICENSE = Apache-2.0
PYTHON_OVOS_DATE_PARSER_LICENSE_FILES = LICENSE
PYTHON_OVOS_DATE_PARSER_DEPENDENCIES = \
	python-dateutil \
	python-quebra-frases \
	python-ovos-number-parser \
	python-dateparser \
	python-ovos-config \
	python-ovos-utils \
	python-ovos-spec-tools \
	python-linguatag \
	python-chronologia

$(eval $(python-package))

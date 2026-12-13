################################################################################
#
# python-ovos-date-parser
#
################################################################################

PYTHON_OVOS_DATE_PARSER_VERSION = 0.45.2a2
PYTHON_OVOS_DATE_PARSER_COMMIT = d1d1904bb8c6df0d9a6656abac4a9aa78850e655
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

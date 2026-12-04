################################################################################
#
# python-ovos-number-parser
#
################################################################################

PYTHON_OVOS_NUMBER_PARSER_VERSION = 0.32.1a3
PYTHON_OVOS_NUMBER_PARSER_COMMIT = 209a1985983eb4fb19a7238c66a0f1f3ede0f149
PYTHON_OVOS_NUMBER_PARSER_SOURCE = ovos-number-parser-$(PYTHON_OVOS_NUMBER_PARSER_COMMIT).tar.gz
PYTHON_OVOS_NUMBER_PARSER_SITE = $(call github,OpenVoiceOS,ovos-number-parser,$(PYTHON_OVOS_NUMBER_PARSER_COMMIT))
PYTHON_OVOS_NUMBER_PARSER_SETUP_TYPE = setuptools
PYTHON_OVOS_NUMBER_PARSER_LICENSE = Apache-2.0
PYTHON_OVOS_NUMBER_PARSER_LICENSE_FILES = LICENSE
PYTHON_OVOS_NUMBER_PARSER_DEPENDENCIES = \
	python-linguatag \
	python-numtag \
	python-unicode-rbnf \
	python-quebra-frases

$(eval $(python-package))

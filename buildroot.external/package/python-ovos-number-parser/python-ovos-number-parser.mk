################################################################################
#
# python-ovos-number-parser
#
################################################################################

PYTHON_OVOS_NUMBER_PARSER_VERSION = 0.32.2a2
PYTHON_OVOS_NUMBER_PARSER_COMMIT = 9cdd2a04fafd419fe05e84ea8687b5d314493d0e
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

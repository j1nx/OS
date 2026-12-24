################################################################################
#
# python-ovos-lang-parser
#
################################################################################

PYTHON_OVOS_LANG_PARSER_VERSION = 0.8.0a3
PYTHON_OVOS_LANG_PARSER_COMMIT = 8152f43320a7c6d81643f4e1bb5f9630010b5b64
PYTHON_OVOS_LANG_PARSER_SOURCE = ovos-lang-parser-$(PYTHON_OVOS_LANG_PARSER_COMMIT).tar.gz
PYTHON_OVOS_LANG_PARSER_SITE = $(call github,OpenVoiceOS,ovos-lang-parser,$(PYTHON_OVOS_LANG_PARSER_COMMIT))

PYTHON_OVOS_LANG_PARSER_SETUP_TYPE = setuptools

PYTHON_OVOS_LANG_PARSER_LICENSE = Apache-2.0
PYTHON_OVOS_LANG_PARSER_LICENSE_FILES = LICENSE

PYTHON_OVOS_LANG_PARSER_DEPENDENCIES = \
	python-ovos-utils \
	python-ovos-spec-tools \
	python-langcodes \
	python-language-data

$(eval $(python-package))

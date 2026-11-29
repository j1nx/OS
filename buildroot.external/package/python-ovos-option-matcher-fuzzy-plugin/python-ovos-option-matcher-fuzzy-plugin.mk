################################################################################
#
# python-ovos-option-matcher-fuzzy-plugin
#
################################################################################

PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_VERSION = 0.0.4a1
PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_COMMIT = 2d04c2fbe1d4a78f0c1112d5250372e5ca3e9397
PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_SOURCE = ovos-option-matcher-fuzzy-plugin-$(PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_COMMIT).tar.gz
PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_SITE = $(call github,OpenVoiceOS,ovos-option-matcher-fuzzy-plugin,$(PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_COMMIT))
PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_SETUP_TYPE = setuptools
PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_LICENSE = Apache-2.0
PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_LICENSE_FILES = LICENSE
PYTHON_OVOS_OPTION_MATCHER_FUZZY_PLUGIN_DEPENDENCIES = \
	python-ovos-plugin-manager \
	python-ovos-utils \
	python-langcodes \
	python-rapidfuzz \
	python-numtag

$(eval $(python-package))

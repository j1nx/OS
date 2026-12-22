################################################################################
#
# python-keyword-template-matcher
#
################################################################################

PYTHON_KEYWORD_TEMPLATE_MATCHER_VERSION = 0.1.11a1
PYTHON_KEYWORD_TEMPLATE_MATCHER_COMMIT = 03daef61d66c916ea5043c9d73f9225bf44eeea8
PYTHON_KEYWORD_TEMPLATE_MATCHER_SOURCE = kw-template-matcher-$(PYTHON_KEYWORD_TEMPLATE_MATCHER_COMMIT).tar.gz
PYTHON_KEYWORD_TEMPLATE_MATCHER_SITE = $(call github,OpenVoiceOS,kw-template-matcher,$(PYTHON_KEYWORD_TEMPLATE_MATCHER_COMMIT))

PYTHON_KEYWORD_TEMPLATE_MATCHER_SETUP_TYPE = setuptools

PYTHON_KEYWORD_TEMPLATE_MATCHER_LICENSE = MIT

PYTHON_KEYWORD_TEMPLATE_MATCHER_DEPENDENCIES = \
	python-simplematch \
	python-ovos-spec-tools \
	python-ovos-bus-client \
	python-ovos-plugin-manager \
	python-ovos-utils

$(eval $(python-package))

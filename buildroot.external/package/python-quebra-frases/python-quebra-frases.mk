################################################################################
#
# python-quebra-frases
#
################################################################################

PYTHON_QUEBRA_FRASES_VERSION = 0.3.8a1
PYTHON_QUEBRA_FRASES_COMMIT = a4bd72fb8c4fe7a569a2da8432c1119d6dc3bca3
PYTHON_QUEBRA_FRASES_SOURCE = quebra_frases-$(PYTHON_QUEBRA_FRASES_COMMIT).tar.gz
PYTHON_QUEBRA_FRASES_SITE = $(call github,OpenVoiceOS,quebra_frases,$(PYTHON_QUEBRA_FRASES_COMMIT))
PYTHON_QUEBRA_FRASES_SETUP_TYPE = setuptools
PYTHON_QUEBRA_FRASES_LICENSE = Apache-2.0
PYTHON_QUEBRA_FRASES_LICENSE_FILES = LICENSE
PYTHON_QUEBRA_FRASES_DEPENDENCIES = python-regex

$(eval $(python-package))

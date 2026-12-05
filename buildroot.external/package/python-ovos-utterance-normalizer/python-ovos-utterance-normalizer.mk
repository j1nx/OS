################################################################################
#
# python-ovos-utterance-normalizer
#
################################################################################

PYTHON_OVOS_UTTERANCE_NORMALIZER_VERSION = 0.2.8a1
PYTHON_OVOS_UTTERANCE_NORMALIZER_COMMIT = 786d7a1cc52215527761ac20d38e7bc52fba6439
PYTHON_OVOS_UTTERANCE_NORMALIZER_SOURCE = ovos-utterance-normalizer-$(PYTHON_OVOS_UTTERANCE_NORMALIZER_COMMIT).tar.gz
PYTHON_OVOS_UTTERANCE_NORMALIZER_SITE = $(call github,OpenVoiceOS,ovos-utterance-normalizer,$(PYTHON_OVOS_UTTERANCE_NORMALIZER_COMMIT))
PYTHON_OVOS_UTTERANCE_NORMALIZER_SETUP_TYPE = setuptools
PYTHON_OVOS_UTTERANCE_NORMALIZER_LICENSE = Apache-2.0
PYTHON_OVOS_UTTERANCE_NORMALIZER_LICENSE_FILES = LICENSE
PYTHON_OVOS_UTTERANCE_NORMALIZER_DEPENDENCIES = \
	python-ovos-utils \
	python-quebra-frases \
	python-ovos-plugin-manager \
	python-ftfy \
	python-numtag

$(eval $(python-package))

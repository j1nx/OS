################################################################################
#
# python-language-data
#
################################################################################

PYTHON_LANGUAGE_DATA_VERSION = 1.4.0
PYTHON_LANGUAGE_DATA_SOURCE = language_data-$(PYTHON_LANGUAGE_DATA_VERSION).tar.gz
PYTHON_LANGUAGE_DATA_SITE = https://files.pythonhosted.org/packages/61/50/2518b4d0805f4d1f10166837829ad0bd71dcee3ec33fa84aa8c0db23c13c

PYTHON_LANGUAGE_DATA_SETUP_TYPE = pep517

PYTHON_LANGUAGE_DATA_LICENSE = MIT
PYTHON_LANGUAGE_DATA_LICENSE_FILES = LICENSE

PYTHON_LANGUAGE_DATA_DEPENDENCIES = \
	host-python-setuptools-scm \
	python-marisa-trie

$(eval $(python-package))

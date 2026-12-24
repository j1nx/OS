################################################################################
#
# python-marisa-trie
#
################################################################################

PYTHON_MARISA_TRIE_VERSION = 1.4.2
PYTHON_MARISA_TRIE_SOURCE = marisa_trie-$(PYTHON_MARISA_TRIE_VERSION).tar.gz
PYTHON_MARISA_TRIE_SITE = https://files.pythonhosted.org/packages/8f/93/103a159d5482b6717ba41a457d167e553d3371f19cf63f21ed4db03ef846

PYTHON_MARISA_TRIE_SETUP_TYPE = setuptools

PYTHON_MARISA_TRIE_LICENSE = MIT AND (BSD-2-Clause OR LGPL-2.1-or-later)
PYTHON_MARISA_TRIE_LICENSE_FILES = LICENSE marisa-trie/COPYING.md

PYTHON_MARISA_TRIE_DEPENDENCIES = \
	host-python-cython

$(eval $(python-package))

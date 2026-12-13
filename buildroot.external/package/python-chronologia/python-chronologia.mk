################################################################################
#
# python-chronologia
#
################################################################################

PYTHON_CHRONOLOGIA_VERSION = 0.60.5a1
PYTHON_CHRONOLOGIA_COMMIT = f0c20f65d74f950cd87e8e6882ea327310ed0bbf
PYTHON_CHRONOLOGIA_SOURCE = chronologia-$(PYTHON_CHRONOLOGIA_COMMIT).tar.gz
PYTHON_CHRONOLOGIA_SITE = $(call github,TigreGotico,chronologia,$(PYTHON_CHRONOLOGIA_COMMIT))
PYTHON_CHRONOLOGIA_SETUP_TYPE = setuptools
PYTHON_CHRONOLOGIA_LICENSE = Apache-2.0
PYTHON_CHRONOLOGIA_LICENSE_FILES = LICENSE
PYTHON_CHRONOLOGIA_DEPENDENCIES = \
	python-numtag \
	python-ovos-spec-tools

PYTHON_CHRONOLOGIA_KEEP_PY_FILES = \
	usr/lib/python3.14/site-packages/chronologia/extract/matcher.py

$(eval $(python-package))

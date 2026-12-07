################################################################################
#
# python-chronologia
#
################################################################################

PYTHON_CHRONOLOGIA_VERSION = 0.56.3a1
PYTHON_CHRONOLOGIA_COMMIT = e8d18e21f2c80a6a940e94d3e8832a77aa808de7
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

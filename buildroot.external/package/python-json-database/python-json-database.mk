################################################################################
#
# python-json-database
#
################################################################################

# Upstream stable release: 0.10.1

PYTHON_JSON_DATABASE_VERSION = 0.10.1
PYTHON_JSON_DATABASE_SOURCE = json_database-$(PYTHON_JSON_DATABASE_VERSION).tar.gz
PYTHON_JSON_DATABASE_SITE = https://files.pythonhosted.org/packages/f7/e3/76532d3523c76ffab8d483a13f3a81446917ddad2fb79486ae2e8e9fa167
PYTHON_JSON_DATABASE_SETUP_TYPE = setuptools
PYTHON_JSON_DATABASE_LICENSE = MIT
PYTHON_JSON_DATABASE_LICENSE_FILES = LICENSE
PYTHON_JSON_DATABASE_DEPENDENCIES = \
	python-combo-lock \
	python-pycryptodomex

$(eval $(python-package))

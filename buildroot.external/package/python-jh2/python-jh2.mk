################################################################################
#
# python-jh2
#
################################################################################

PYTHON_JH2_VERSION = 5.0.15
PYTHON_JH2_SOURCE = jh2-$(PYTHON_JH2_VERSION).tar.gz
PYTHON_JH2_SITE = https://files.pythonhosted.org/packages/57/fa/a3ba1417800b142d6777c48657f6b01fc46bd1a4777aba979463e36d78c5
PYTHON_JH2_SETUP_TYPE = maturin
PYTHON_JH2_LICENSE = MIT
PYTHON_JH2_LICENSE_FILES = LICENSE

$(eval $(python-package))

################################################################################
#
# python-qh3
#
################################################################################

PYTHON_QH3_VERSION = 2.1.0
PYTHON_QH3_SOURCE = qh3-$(PYTHON_QH3_VERSION).tar.gz
PYTHON_QH3_SITE = https://files.pythonhosted.org/packages/df/c3/777d963d852a19c1777eb74ab543d00d8b95592a849174d9a4f3b1c3f51a
PYTHON_QH3_SETUP_TYPE = maturin
PYTHON_QH3_LICENSE = BSD-3-Clause
PYTHON_QH3_LICENSE_FILES = LICENSE
PYTHON_QH3_DEPENDENCIES += host-clang

PYTHON_QH3_ENV += LIBCLANG_PATH="$(HOST_DIR)/lib"

$(eval $(python-package))

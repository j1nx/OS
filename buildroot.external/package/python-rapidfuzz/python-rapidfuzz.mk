################################################################################
#
# python-rapidfuzz
#
################################################################################

PYTHON_RAPIDFUZZ_VERSION = 3.14.6
PYTHON_RAPIDFUZZ_SOURCE = rapidfuzz-$(PYTHON_RAPIDFUZZ_VERSION).tar.gz
PYTHON_RAPIDFUZZ_SITE = https://files.pythonhosted.org/packages/18/97/226c43b7b5d957bc3840ed52ea99eed261f99834c4619be7a4742cbaeafa
PYTHON_RAPIDFUZZ_SETUP_TYPE = pep517
PYTHON_RAPIDFUZZ_LICENSE = MIT
PYTHON_RAPIDFUZZ_LICENSE_FILES = LICENSE

PYTHON_RAPIDFUZZ_DEPENDENCIES = \
        host-cmake \
	host-ninja \
        host-python-cython \
        host-python-scikit-build-core

PYTHON_RAPIDFUZZ_ENV = \
        SKBUILD_CMAKE_TOOLCHAIN_FILE="$(HOST_DIR)/share/buildroot/toolchainfile.cmake" \
        SKBUILD_CMAKE_PYTHON_HINTS=OFF \
        SKBUILD_WHEEL_CMAKE=ON \
        SKBUILD_INSTALL_STRIP=OFF

$(eval $(python-package))

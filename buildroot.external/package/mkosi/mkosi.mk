################################################################################
#
# mkosi
#
################################################################################

MKOSI_VERSION = v27.1
MKOSI_SITE = $(call github,systemd,mkosi,$(MKOSI_VERSION))
MKOSI_LICENSE = LGPL-2.1
MKOSI_LICENSE_FILES = LICENSES/LGPL-2.1-or-later.txt
MKOSI_SETUP_TYPE = setuptools

HOST_MKOSI_DEPENDENCIES = \
	host-python-setuptools-scm

$(eval $(host-python-package))

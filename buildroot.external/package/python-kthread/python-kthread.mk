################################################################################
#
# python-kthread
#
################################################################################

# Upstream stable release: 0.2.3
# https://github.com/munshigroup/kthread

PYTHON_KTHREAD_VERSION = 0.2.3
PYTHON_KTHREAD_SOURCE = kthread-$(PYTHON_KTHREAD_VERSION).tar.gz
PYTHON_KTHREAD_SITE = https://files.pythonhosted.org/packages/18/9b/aa1b48c3cf6e1a914ee5eee1fed77cd7217fb0a35c07c345da4ec5215cae
PYTHON_KTHREAD_SETUP_TYPE = setuptools
PYTHON_KTHREAD_LICENSE = MIT
PYTHON_KTHREAD_LICENSE_FILES = LICENSE

$(eval $(python-package))

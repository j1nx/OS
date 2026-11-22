################################################################################
#
# python-ovos-tui-client
#
################################################################################

PYTHON_OVOS_TUI_CLIENT_VERSION = 0.3.0a19
PYTHON_OVOS_TUI_CLIENT_COMMIT = fb44482a33a067d36907042ac4fa0f9792702e76
PYTHON_OVOS_TUI_CLIENT_SOURCE = ovos-tui-client-$(PYTHON_OVOS_TUI_CLIENT_COMMIT).tar.gz
PYTHON_OVOS_TUI_CLIENT_SITE = $(call github,andlo,ovos-tui-client,$(PYTHON_OVOS_TUI_CLIENT_COMMIT))
PYTHON_OVOS_TUI_CLIENT_SETUP_TYPE = setuptools
PYTHON_OVOS_TUI_CLIENT_LICENSE = Apache-2.0
PYTHON_OVOS_TUI_CLIENT_LICENSE_FILES = LICENSE
PYTHON_OVOS_TUI_CLIENT_DEPENDENCIES = \
	python-textual \
	python-linkify-it-py \
	python-packaging \
	python-ovos-bus-client \
	python-ovos-config \
	python-ovos-utils \
	python-ovos-routing-judge

$(eval $(python-package))

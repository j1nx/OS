################################################################################
#
# python-ovos-routing-judge
#
################################################################################

PYTHON_OVOS_ROUTING_JUDGE_VERSION = 0.0.5
PYTHON_OVOS_ROUTING_JUDGE_COMMIT = e0d9a96b8b27726f99a3f7d5fe8069d236673a5f
PYTHON_OVOS_ROUTING_JUDGE_SOURCE = ovos-routing-judge-$(PYTHON_OVOS_ROUTING_JUDGE_COMMIT).tar.gz
PYTHON_OVOS_ROUTING_JUDGE_SITE = $(call github,emkay-voice,ovos-routing-judge,$(PYTHON_OVOS_ROUTING_JUDGE_COMMIT))
PYTHON_OVOS_ROUTING_JUDGE_SETUP_TYPE = setuptools
PYTHON_OVOS_ROUTING_JUDGE_LICENSE = Apache-2.0
PYTHON_OVOS_ROUTING_JUDGE_LICENSE_FILES = LICENSE

$(eval $(python-package))

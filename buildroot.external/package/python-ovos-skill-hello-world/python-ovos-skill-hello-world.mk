################################################################################
#
# python-ovos-skill-hello-world
#
################################################################################

PYTHON_OVOS_SKILL_HELLO_WORLD_VERSION = 0.6.1a1
PYTHON_OVOS_SKILL_HELLO_WORLD_SOURCE = ovos_skill_hello_world-$(PYTHON_OVOS_SKILL_HELLO_WORLD_VERSION).tar.gz
PYTHON_OVOS_SKILL_HELLO_WORLD_SITE = https://files.pythonhosted.org/packages/d7/c8/549af9d1e21d1b104f228b92ca030bacfdd1f58723b46d073c602f4a72ab

PYTHON_OVOS_SKILL_HELLO_WORLD_SETUP_TYPE = setuptools

PYTHON_OVOS_SKILL_HELLO_WORLD_LICENSE = Apache-2.0
PYTHON_OVOS_SKILL_HELLO_WORLD_LICENSE_FILES = LICENSE

PYTHON_OVOS_SKILL_HELLO_WORLD_DEPENDENCIES = \
	python-ovos-utils \
	python-ovos-workshop \
	python-ovos-plugin-manager

$(eval $(python-package))

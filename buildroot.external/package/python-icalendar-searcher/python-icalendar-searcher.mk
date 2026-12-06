################################################################################
#
# python-icalendar-searcher
#
################################################################################

PYTHON_ICALENDAR_SEARCHER_VERSION = 1.3.0
PYTHON_ICALENDAR_SEARCHER_SOURCE = icalendar_searcher-$(PYTHON_ICALENDAR_SEARCHER_VERSION).tar.gz
PYTHON_ICALENDAR_SEARCHER_SITE = https://files.pythonhosted.org/packages/a2/6f/42fd52fe3d216d8681ac3b05ddf76ff735ed518a289189558400ca676ee1
PYTHON_ICALENDAR_SEARCHER_SETUP_TYPE = hatch
PYTHON_ICALENDAR_SEARCHER_LICENSE = GPL-3.0-or-later OR Apache-2.0
PYTHON_ICALENDAR_SEARCHER_LICENSE_FILES = COPYING.GPL COPYING.APACHE
PYTHON_ICALENDAR_SEARCHER_DEPENDENCIES = \
	host-python-hatch-vcs \
	python-icalendar \
	python-recurring-ical-events

$(eval $(python-package))

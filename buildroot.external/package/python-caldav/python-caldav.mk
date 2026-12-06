################################################################################
#
# python-caldav
#
################################################################################

PYTHON_CALDAV_VERSION = 3.7.0
PYTHON_CALDAV_SOURCE = caldav-$(PYTHON_CALDAV_VERSION).tar.gz
PYTHON_CALDAV_SITE = https://files.pythonhosted.org/packages/0c/04/d083c70cbdf6a201fd4a9c6184b3470bda55f14b13979ade80a5909fa623
PYTHON_CALDAV_SETUP_TYPE = hatch
PYTHON_CALDAV_DEPENDENCIES = \
    host-python-hatch-vcs \
    python-lxml \
    python-niquests \
    python-recurring-ical-events \
    python-icalendar \
    python-icalendar-searcher \
    python-dnspython \
    python-dateutil \
    python-pyyaml \
    python-calendaring-config
PYTHON_CALDAV_LICENSE = GPL-3.0-or-later OR Apache-2.0
PYTHON_CALDAV_LICENSE_FILES = COPYING.APACHE COPYING.GPL

$(eval $(python-package))

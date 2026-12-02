"""Constants for the Ablago integration."""

from datetime import timedelta
import logging

DOMAIN = "ablago"

LOGGER = logging.getLogger(__package__)

# Kind of config entry: the counters of one person, or the device "Ablago · System" (key level "system status").
CONF_KIND = "kind"
KIND_PERSON = "person"
KIND_SYSTEM = "system"
SYSTEM_TITLE = "Ablago · System"

# Ablago answers unchanged counters with 304 and no body, so polling once a minute costs next to nothing.
UPDATE_INTERVAL_COUNTERS = timedelta(minutes=1)
UPDATE_INTERVAL_HEALTH = timedelta(minutes=1)
# The system status reads the same data as the overview of the workbench; every five minutes is plenty.
UPDATE_INTERVAL_SYSTEM = timedelta(minutes=5)
# Home Assistant asks GitHub and the package catalogs itself, Ablago makes no outbound connection for this.
# Once a day keeps well below the GitHub limit for anonymous requests; "update_entity" checks right away.
UPDATE_INTERVAL_RELEASES = timedelta(days=1)

# The newest stable release of Ablago ("Latest release" on GitHub stays with the stable one).
GITHUB_LATEST_RELEASE = "https://api.github.com/repos/motom001/dms/releases/latest"

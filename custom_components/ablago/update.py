"""Update entities of the device "Ablago · System": Ablago and every installed package.

Only a notice with a link to what is new: there is no install button. Updates are installed in Ablago itself. The
installed version comes from Ablago, the newest version Home Assistant asks GitHub and the package catalogs for.
"""

from __future__ import annotations

from homeassistant.components.update import UpdateEntity, UpdateEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import AblagoConfigEntry, AblagoReleaseCoordinator, AblagoSystemCoordinator, Release
from .entity import AblagoEntity

PARALLEL_UPDATES = 0

ABLAGO = UpdateEntityDescription(key="ablago_update", translation_key="ablago")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AblagoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the update entities; packages installed later get theirs when the system status names them."""
    system, releases = entry.runtime_data.system, entry.runtime_data.releases
    if system is None or releases is None:
        return
    version = system.data.version
    async_add_entities([AblagoUpdate(releases, ABLAGO, sw_version=version)])
    added: set[str] = set()

    @callback
    def add_packages() -> None:
        new = [p for p in system.data.pakete or () if p.id not in added]
        added.update(p.id for p in new)
        async_add_entities(
            AblagoPackageUpdate(releases, system, p.id, p.name, sw_version=system.data.version) for p in new
        )

    add_packages()
    entry.async_on_unload(system.async_add_listener(add_packages))


class AblagoUpdate(AblagoEntity[AblagoReleaseCoordinator], UpdateEntity):
    """Ablago itself: installed version from Ablago, newest stable release from GitHub."""

    @property
    def _system(self) -> AblagoSystemCoordinator:
        return self.coordinator.system

    @property
    def installed_version(self) -> str | None:
        """Version installed in Ablago."""
        return self._system.data.version if self._system.data else None

    def _release(self) -> Release | None:
        return self.coordinator.data.ablago if self.coordinator.data else None

    @property
    def latest_version(self) -> str | None:
        """Newest stable release; while it is unknown, the installed version (no update shown)."""
        release = self._release()
        return release.version if release else self.installed_version

    @property
    def release_url(self) -> str | None:
        """Release notes on GitHub."""
        release = self._release()
        return release.url if release else None

    @property
    def release_summary(self) -> str | None:
        """Title of the release."""
        release = self._release()
        return release.summary if release else None


class AblagoPackageUpdate(AblagoEntity[AblagoReleaseCoordinator], UpdateEntity):
    """One installed package: installed version from Ablago, newest version from the catalog it came from."""

    def __init__(
        self,
        coordinator: AblagoReleaseCoordinator,
        system: AblagoSystemCoordinator,
        package_id: str,
        name: str,
        sw_version: str | None,
    ) -> None:
        """Initialize the package update; the name is the package's, as Ablago shows it."""
        super().__init__(
            coordinator,
            UpdateEntityDescription(key=f"package_{package_id}", translation_key="package"),
            sw_version=sw_version,
        )
        self.system = system
        self.package_id = package_id
        self._attr_translation_placeholders = {"name": name}

    async def async_added_to_hass(self) -> None:
        """Also follow the system status: a package update in Ablago changes the installed version."""
        await super().async_added_to_hass()
        self.async_on_remove(self.system.async_add_listener(self._handle_coordinator_update))

    def _installed(self) -> str | None:
        data = self.system.data
        return next((p.version for p in data.pakete or () if p.id == self.package_id), None) if data else None

    @property
    def available(self) -> bool:
        """Unavailable once the package is no longer installed (or its area no longer managed)."""
        return super().available and self.system.last_update_success and self._installed() is not None

    @property
    def installed_version(self) -> str | None:
        """Version installed in Ablago."""
        return self._installed()

    def _release(self) -> Release | None:
        return self.coordinator.data.packages.get(self.package_id) if self.coordinator.data else None

    @property
    def latest_version(self) -> str | None:
        """Newest version in the catalog; uploaded packages and unknown ones show no update."""
        release = self._release()
        return release.version if release else self.installed_version

    @property
    def release_url(self) -> str | None:
        """Link to the changes, when the catalog names one."""
        release = self._release()
        return release.url if release else None

    @property
    def release_summary(self) -> str | None:
        """Changes in a few words, when the catalog names them."""
        release = self._release()
        return release.summary if release else None

"""The Ablago integration: counters of one person, or the device "Ablago · System", in a self-hosted Ablago."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import CONF_KIND, DOMAIN, KIND_SYSTEM
from .coordinator import (
    AblagoConfigEntry,
    AblagoCounterCoordinator,
    AblagoData,
    AblagoHealthCoordinator,
    AblagoReleaseCoordinator,
    AblagoSystemCoordinator,
    create_client,
)

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.UPDATE]


async def async_setup_entry(hass: HomeAssistant, entry: AblagoConfigEntry) -> bool:
    """Set up Ablago from a config entry."""
    client = create_client(hass, dict(entry.data))
    health = AblagoHealthCoordinator(hass, entry, client)

    if entry.data.get(CONF_KIND) == KIND_SYSTEM:
        system = AblagoSystemCoordinator(hass, entry, client)
        # Raises ConfigEntryNotReady when Ablago is unreachable and starts reauth when the key is rejected.
        await system.async_config_entry_first_refresh()
        releases = AblagoReleaseCoordinator(hass, entry, system)
        # Never fails: GitHub or a catalog not answering only leaves the newest version unknown.
        await releases.async_config_entry_first_refresh()
        await health.async_config_entry_first_refresh()
        entry.runtime_data = AblagoData(health=health, system=system, releases=releases)
        entry.async_on_unload(system.async_add_listener(_follow_system(hass, entry, system, releases)))
    else:
        counters = AblagoCounterCoordinator(hass, entry, client)
        await counters.async_config_entry_first_refresh()
        await health.async_config_entry_first_refresh()
        entry.runtime_data = AblagoData(health=health, counters=counters)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _follow_system(
    hass: HomeAssistant, entry: AblagoConfigEntry, system: AblagoSystemCoordinator, releases: AblagoReleaseCoordinator
) -> Callable[[], None]:
    """After each system status: new packages get their newest version right away, the device its Ablago version."""
    known = {p.id for p in system.data.pakete or ()}
    version = system.data.version

    @callback
    def follow() -> None:
        nonlocal known, version
        if system.data is None:
            return
        now = {p.id for p in system.data.pakete or ()}
        if now - known:
            hass.async_create_task(releases.async_request_refresh())
        known = now
        if system.data.version != version:
            version = system.data.version
            registry = dr.async_get(hass)
            if device := registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id):
                registry.async_update_device(device.id, sw_version=version)

    return follow


async def async_unload_entry(hass: HomeAssistant, entry: AblagoConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

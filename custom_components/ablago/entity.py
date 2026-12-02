"""Base entity for the Ablago integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import (
    AblagoCounterCoordinator,
    AblagoHealthCoordinator,
    AblagoReleaseCoordinator,
    AblagoSystemCoordinator,
)


class AblagoEntity[
    CoordinatorT: AblagoCounterCoordinator
    | AblagoHealthCoordinator
    | AblagoSystemCoordinator
    | AblagoReleaseCoordinator
](CoordinatorEntity[CoordinatorT]):
    """One device per config entry: a person in an Ablago, or "Ablago · System"."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: CoordinatorT, description: EntityDescription, sw_version: str | None = None
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        # Ablago does not tell a key of the level "counters only" its version or owner (motom001/dms#1067), so a
        # person's device has neither; it is named after the config entry, which users rename per person. The device
        # "Ablago · System" knows the version from the system status.
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="Ablago",
            name=entry.title,
            sw_version=sw_version,
            configuration_url=entry.runtime_data.health.client.adresse,
        )

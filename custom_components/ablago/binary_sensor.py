"""Binary sensors for the Ablago integration."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import AblagoConfigEntry, AblagoCounterCoordinator, AblagoHealthCoordinator
from .entity import AblagoEntity

PARALLEL_UPDATES = 0

NEW_MAIL = BinarySensorEntityDescription(key="has_new_mail", translation_key="has_new_mail")
CONNECTIVITY = BinarySensorEntityDescription(
    key="connectivity",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AblagoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    data = entry.runtime_data
    if data.counters is not None:
        async_add_entities([AblagoNewMailBinarySensor(data.counters, NEW_MAIL)])
    version = data.system.data.version if data.system is not None else None
    async_add_entities([AblagoConnectivityBinarySensor(data.health, CONNECTIVITY, sw_version=version)])


class AblagoNewMailBinarySensor(AblagoEntity[AblagoCounterCoordinator], BinarySensorEntity):
    """On while there is new mail for the person, the simple trigger for a lamp or a notification."""

    @property
    def is_on(self) -> bool:
        """Return True if there is new mail."""
        return self.coordinator.data.neue_post > 0


class AblagoConnectivityBinarySensor(AblagoEntity[AblagoHealthCoordinator], BinarySensorEntity):
    """On while Ablago runs and its database answers."""

    @property
    def is_on(self) -> bool:
        """Return True if Ablago is reachable and ready."""
        return self.coordinator.data is not None and self.coordinator.data.ok

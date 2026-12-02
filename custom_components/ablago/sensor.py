"""Sensors for the Ablago integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ablago import Betriebszustand, Zaehlerstand

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import AblagoConfigEntry, AblagoCounterCoordinator, AblagoSystemCoordinator
from .entity import AblagoEntity

# All entities read from the coordinators; nothing is sent to Ablago per entity.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class AblagoSensorEntityDescription(SensorEntityDescription):
    """Describes an Ablago sensor."""

    value_fn: Callable[[Zaehlerstand], int | datetime | None]


SENSORS: tuple[AblagoSensorEntityDescription, ...] = (
    AblagoSensorEntityDescription(
        key="new_mail",
        translation_key="new_mail",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.neue_post,
    ),
    AblagoSensorEntityDescription(
        key="to_do",
        translation_key="to_do",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.zu_erledigen,
    ),
    AblagoSensorEntityDescription(
        key="overdue",
        translation_key="overdue",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.ueberfaellig,
    ),
    AblagoSensorEntityDescription(
        key="last_change",
        translation_key="last_change",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda data: data.geaendert,
    ),
)


# States of the backup as Ablago names them; "zu-alt" becomes "too_old" (Home Assistant wants lower case and "_").
BACKUP_STATES = {"ok": "ok", "zu-alt": "too_old", "fehlgeschlagen": "failed", "keine": "none"}
# Levels of the warnings in the overview of the workbench (red, yellow, note).
LEVELS = {"critical": "kritisch", "warnings": "warnung", "notes": "hinweis"}


@dataclass(frozen=True, kw_only=True)
class AblagoSystemSensorEntityDescription(SensorEntityDescription):
    """Describes a sensor of the device "Ablago · System"."""

    value_fn: Callable[[Betriebszustand], str | int | datetime | None]
    attributes_fn: Callable[[Betriebszustand], dict[str, Any]] | None = None
    #: Only when the person behind the key manages the backup (Ablago sends no backup otherwise).
    needs_backup: bool = False


def _count(level: str) -> Callable[[Betriebszustand], int]:
    return lambda data: (
        data.kritisch if level == "kritisch" else data.warnungen if level == "warnung" else data.hinweise
    )


def _codes(level: str) -> Callable[[Betriebszustand], dict[str, Any]]:
    """Fixed codes of the warnings, e.g. "sicherung.fehler"; never text, names or paths (motom001/dms#1822)."""
    return lambda data: {"codes": list(dict.fromkeys(c.code for c in data.codes if c.stufe == level))}


SYSTEM_SENSORS: tuple[AblagoSystemSensorEntityDescription, ...] = (
    AblagoSystemSensorEntityDescription(
        key="backup",
        translation_key="backup",
        device_class=SensorDeviceClass.ENUM,
        options=sorted(set(BACKUP_STATES.values())),
        value_fn=lambda data: BACKUP_STATES.get(data.sicherung.zustand) if data.sicherung else None,
        needs_backup=True,
    ),
    AblagoSystemSensorEntityDescription(
        key="last_backup",
        translation_key="last_backup",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda data: data.sicherung.letzte_erfolgreiche if data.sicherung else None,
        needs_backup=True,
    ),
    *(
        AblagoSystemSensorEntityDescription(
            key=key,
            translation_key=key,
            state_class=SensorStateClass.MEASUREMENT,
            value_fn=_count(level),
            attributes_fn=_codes(level),
            # Notes are rarely worth an automation; they are there for whoever wants them.
            entity_registry_enabled_default=level != "hinweis",
            entity_category=EntityCategory.DIAGNOSTIC if level == "hinweis" else None,
        )
        for key, level in LEVELS.items()
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AblagoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    data = entry.runtime_data
    if data.counters is not None:
        async_add_entities(AblagoSensor(data.counters, description) for description in SENSORS)
    if data.system is not None:
        system = data.system
        async_add_entities(
            AblagoSystemSensor(system, description, sw_version=system.data.version)
            for description in SYSTEM_SENSORS
            if not description.needs_backup or system.data.sicherung is not None
        )


class AblagoSensor(AblagoEntity[AblagoCounterCoordinator], SensorEntity):
    """A counter of one person."""

    entity_description: AblagoSensorEntityDescription

    @property
    def native_value(self) -> int | datetime | None:
        """Return the current value."""
        return self.entity_description.value_fn(self.coordinator.data)


class AblagoSystemSensor(AblagoEntity[AblagoSystemCoordinator], SensorEntity):
    """Backup and warnings of an Ablago, as the overview of the workbench shows them."""

    entity_description: AblagoSystemSensorEntityDescription

    @property
    def native_value(self) -> str | int | datetime | None:
        """Return the current value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the codes of the warnings of this level."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)

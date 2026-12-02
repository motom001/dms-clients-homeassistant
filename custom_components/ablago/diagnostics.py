"""Diagnostics for the Ablago integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant

from .coordinator import AblagoConfigEntry

# The address can point into the home network or name the household; the key opens the counters or system status.
TO_REDACT = {CONF_API_KEY, CONF_URL}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: AblagoConfigEntry) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    data = entry.runtime_data
    health = data.health.data
    result: dict[str, Any] = {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "health": asdict(health) if health is not None else None,
    }
    if data.counters is not None:
        result["counters"] = asdict(data.counters.data)
    if data.system is not None:
        # Only codes and numbers; the catalog addresses can point into the home network.
        system = asdict(data.system.data)
        for package in system.get("pakete") or []:
            package["katalog"] = "**REDACTED**" if package.get("katalog") else None
        result["system"] = system
    if data.releases is not None and data.releases.data is not None:
        result["releases"] = asdict(data.releases.data)
    return result

"""Tests for the device "Ablago · System" (key level "system status", motom001/dms#1822, dms-clients#54)."""

from __future__ import annotations

from collections.abc import Generator
import dataclasses
from unittest.mock import AsyncMock, MagicMock, patch

from ablago import AblagoAuthError, Paketstand
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.ablago.const import (
    CONF_KIND,
    DOMAIN,
    GITHUB_LATEST_RELEASE,
    KIND_PERSON,
    KIND_SYSTEM,
    SYSTEM_TITLE,
    UPDATE_INTERVAL_SYSTEM,
)
from custom_components.ablago.coordinator import release_from_catalog
from custom_components.ablago.diagnostics import async_get_config_entry_diagnostics
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_API_KEY, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import BETRIEB, CATALOG, SYSTEM_KEY, USER_INPUT

GITHUB = {
    "tag_name": "v0.350.0",
    "html_url": "https://github.com/motom001/dms/releases/tag/v0.350.0",
    "name": "0.350.0",
}
KATALOG = {
    "format": 1,
    "pakete": [
        {
            "id": "rechnungen",
            "aktuell": "1.5.0",
            "versionen": [{"version": "1.5.0", "changelog": "Neues Feld Skonto."}, {"version": "1.4.0"}],
        },
        {"id": "vertraege", "aktuell": "2.0.0", "versionen": [{"version": "2.0.0", "changelog": None}]},
    ],
}


@pytest.fixture
def web(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """GitHub and the package catalog answer."""
    aioclient_mock.get(GITHUB_LATEST_RELEASE, json=GITHUB)
    aioclient_mock.get(CATALOG, json=KATALOG)
    return aioclient_mock


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _entity(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        key.split(":")[0], DOMAIN, f"{entry.entry_id}_{key.split(':')[1]}"
    )
    assert entity_id, key
    return entity_id


# ---------- Config flow ----------


@pytest.fixture
def no_setup() -> Generator[AsyncMock]:
    """Do not set up the entry after the flow."""
    with patch("custom_components.ablago.async_setup_entry", return_value=True) as setup:
        yield setup


async def test_flow_detects_system_key(hass: HomeAssistant, mock_client: MagicMock, no_setup: AsyncMock) -> None:
    """A key of the level "system status" sets up "Ablago · System", nobody has to choose."""
    mock_client.zaehler.side_effect = AblagoAuthError("nur Betriebszustand", status=403)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, CONF_API_KEY: SYSTEM_KEY})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == SYSTEM_TITLE
    assert result["data"] == {**USER_INPUT, CONF_API_KEY: SYSTEM_KEY, CONF_KIND: KIND_SYSTEM}
    mock_client.betriebszustand.assert_awaited_once()


async def test_flow_other_403(hass: HomeAssistant, mock_client: MagicMock, no_setup: AsyncMock) -> None:
    """A key that reads neither counters nor system status is turned down clearly."""
    mock_client.zaehler.side_effect = AblagoAuthError("nein", status=403)
    mock_client.betriebszustand.side_effect = AblagoAuthError("nein", status=403)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_API_KEY: "system_key_needed"}


async def test_reauth_system_needs_system_key(
    hass: HomeAssistant, mock_client: MagicMock, mock_system_entry: MockConfigEntry, no_setup: AsyncMock
) -> None:
    """The system entry stays the system entry: a counters key is turned down, a system key works."""
    mock_system_entry.add_to_hass(hass)
    result = await mock_system_entry.start_reauth_flow(hass)
    mock_client.betriebszustand.side_effect = AblagoAuthError("nur Zähler", status=403)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "dms_zaehler"})
    assert result["errors"] == {CONF_API_KEY: "system_key_needed"}
    mock_client.zaehler.assert_not_awaited()
    mock_client.betriebszustand.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "dms_betrieb_neu"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_system_entry.data[CONF_API_KEY] == "dms_betrieb_neu"
    assert mock_system_entry.data[CONF_KIND] == KIND_SYSTEM


async def test_reauth_person_turns_down_system_key(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry, no_setup: AsyncMock
) -> None:
    """A person's entry (also from before "Ablago · System") does not become the system entry."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reauth_flow(hass)
    mock_client.zaehler.side_effect = AblagoAuthError("nur Betriebszustand", status=403)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: SYSTEM_KEY})
    assert result["errors"] == {CONF_API_KEY: "counters_key_needed"}
    mock_client.betriebszustand.assert_not_awaited()
    assert CONF_KIND not in mock_config_entry.data or mock_config_entry.data[CONF_KIND] == KIND_PERSON


# ---------- Entities ----------


async def test_system_entities(
    hass: HomeAssistant, mock_client: MagicMock, mock_system_entry: MockConfigEntry, web: AiohttpClientMocker
) -> None:
    """Updates for Ablago and the packages, backup and warnings; no counters."""
    await _setup(hass, mock_system_entry)
    assert mock_system_entry.state is ConfigEntryState.LOADED
    mock_client.zaehler.assert_not_awaited()

    ablago = hass.states.get(_entity(hass, mock_system_entry, "update:ablago_update"))
    assert ablago.state == STATE_ON
    assert ablago.attributes["installed_version"] == "0.349.0"
    assert ablago.attributes["latest_version"] == "0.350.0"
    assert ablago.attributes["release_url"] == GITHUB["html_url"]
    # Only a notice: installing happens in Ablago.
    assert ablago.attributes["supported_features"] == 0

    rechnungen = hass.states.get(_entity(hass, mock_system_entry, "update:package_rechnungen"))
    assert rechnungen.state == STATE_ON
    assert rechnungen.attributes["latest_version"] == "1.5.0"
    assert rechnungen.attributes["release_summary"] == "Neues Feld Skonto."
    assert rechnungen.attributes["friendly_name"] == "Ablago · System Package Rechnungen"
    assert hass.states.get(_entity(hass, mock_system_entry, "update:package_vertraege")).state == STATE_OFF
    # Uploaded packages have no catalog: no update shown.
    assert hass.states.get(_entity(hass, mock_system_entry, "update:package_eigenes")).state == STATE_OFF

    assert hass.states.get(_entity(hass, mock_system_entry, "sensor:backup")).state == "ok"
    assert hass.states.get(_entity(hass, mock_system_entry, "sensor:last_backup")).state == "2026-12-02T03:00:12+00:00"
    critical = hass.states.get(_entity(hass, mock_system_entry, "sensor:critical"))
    assert critical.state == "1"
    assert critical.attributes["codes"] == ["sicherung.extern-fehler"]
    warnings = hass.states.get(_entity(hass, mock_system_entry, "sensor:warnings"))
    assert warnings.state == "2"
    assert warnings.attributes["codes"] == ["mail", "postfach.anmelden"]
    notes = er.async_get(hass).async_get(_entity(hass, mock_system_entry, "sensor:notes"))
    assert notes.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get(_entity(hass, mock_system_entry, "binary_sensor:connectivity")).state == STATE_ON
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{mock_system_entry.entry_id}_new_mail") is None

    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, mock_system_entry.entry_id), mock_system_entry.entry_id
    )
    assert device.name == SYSTEM_TITLE
    assert device.sw_version == "0.349.0"


async def test_github_not_answering(
    hass: HomeAssistant, mock_client: MagicMock, mock_system_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """Without GitHub or catalog, no update is shown; the entry still loads."""
    aioclient_mock.get(GITHUB_LATEST_RELEASE, status=503)
    aioclient_mock.get(CATALOG, exc=TimeoutError())
    await _setup(hass, mock_system_entry)
    assert mock_system_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(_entity(hass, mock_system_entry, "update:ablago_update")).state == STATE_OFF
    assert hass.states.get(_entity(hass, mock_system_entry, "update:package_rechnungen")).state == STATE_OFF


async def test_without_areas(
    hass: HomeAssistant, mock_client: MagicMock, mock_system_entry: MockConfigEntry, web: AiohttpClientMocker
) -> None:
    """Whoever does not manage backup or packages gets neither entities for them."""
    mock_client.betriebszustand.return_value = dataclasses.replace(BETRIEB, pakete=None, sicherung=None)
    await _setup(hass, mock_system_entry)
    registry = er.async_get(hass)
    keys = {e.unique_id for e in er.async_entries_for_config_entry(registry, mock_system_entry.entry_id)}
    prefix = f"{mock_system_entry.entry_id}_"
    assert {k.removeprefix(prefix) for k in keys} == {"ablago_update", "critical", "warnings", "notes", "connectivity"}
    assert not any(str(c[1]) == CATALOG for c in web.mock_calls)


async def test_new_package_and_version(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_system_entry: MockConfigEntry,
    web: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A package installed later gets its entity; an update in Ablago changes installed version and device."""
    await _setup(hass, mock_system_entry)
    neu = Paketstand("steuer", "Steuer", "1.0.0", CATALOG)
    mock_client.betriebszustand.return_value = dataclasses.replace(
        BETRIEB, version="0.350.0", pakete=(*BETRIEB.pakete, neu)
    )
    freezer.tick(UPDATE_INTERVAL_SYSTEM)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, mock_system_entry, "update:package_steuer")).state == STATE_OFF
    assert hass.states.get(_entity(hass, mock_system_entry, "update:ablago_update")).state == STATE_OFF
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, mock_system_entry.entry_id), mock_system_entry.entry_id
    )
    assert device.sw_version == "0.350.0"

    # Removed again: unavailable instead of a stale version.
    mock_client.betriebszustand.return_value = BETRIEB
    freezer.tick(UPDATE_INTERVAL_SYSTEM)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, mock_system_entry, "update:package_steuer")).state == STATE_UNAVAILABLE


async def test_key_rejected_starts_reauth(
    hass: HomeAssistant, mock_client: MagicMock, mock_system_entry: MockConfigEntry, web: AiohttpClientMocker
) -> None:
    """Revoked key, or its person no longer manages anything: reauth."""
    mock_client.betriebszustand.side_effect = AblagoAuthError("verwaltet nichts", status=403)
    await _setup(hass, mock_system_entry)
    assert mock_system_entry.state is ConfigEntryState.SETUP_ERROR
    assert [f["context"]["source"] for f in hass.config_entries.flow.async_progress()] == ["reauth"]


async def test_diagnostics(
    hass: HomeAssistant, mock_client: MagicMock, mock_system_entry: MockConfigEntry, web: AiohttpClientMocker
) -> None:
    """Diagnostics hide address, key and catalog addresses."""
    await _setup(hass, mock_system_entry)
    d = await async_get_config_entry_diagnostics(hass, mock_system_entry)
    assert d["entry"][CONF_API_KEY] == "**REDACTED**"
    assert {p["katalog"] for p in d["system"]["pakete"]} == {"**REDACTED**", None}
    assert d["releases"]["ablago"]["version"] == "0.350.0"
    assert "counters" not in d


def test_release_from_catalog() -> None:
    """Current version, moved packages, changelog as link or text."""
    assert release_from_catalog(KATALOG, "rechnungen").version == "1.5.0"
    assert release_from_catalog(KATALOG, "fehlt") is None
    umgezogen = {"pakete": [{"id": "texterkennung.fra", "ersetzt": ["texterkennung_fra"], "aktuell": "2.0.0"}]}
    assert release_from_catalog(umgezogen, "texterkennung_fra").version == "2.0.0"
    link = {
        "pakete": [
            {"id": "a", "aktuell": "1.0.0", "versionen": [{"version": "1.0.0", "changelog": "https://x.example.org"}]}
        ]
    }
    assert release_from_catalog(link, "a").url == "https://x.example.org"
    assert release_from_catalog(link, "a").summary is None

"""Data update coordinators for the Ablago integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, override

from ablago import (
    AblagoAuthError,
    AblagoClient,
    AblagoConnectionError,
    AblagoError,
    AblagoSSLError,
    Betriebszustand,
    Gesundheit,
    Zaehlerstand,
)
import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    GITHUB_LATEST_RELEASE,
    LOGGER,
    UPDATE_INTERVAL_COUNTERS,
    UPDATE_INTERVAL_HEALTH,
    UPDATE_INTERVAL_RELEASES,
    UPDATE_INTERVAL_SYSTEM,
)

type AblagoConfigEntry = ConfigEntry[AblagoData]

# Release notes in Home Assistant show at most 255 characters as summary.
SUMMARY_MAX = 255
RELEASE_TIMEOUT = aiohttp.ClientTimeout(total=30)


@dataclass
class AblagoData:
    """Runtime data of one config entry: the counters of one person, or the device "Ablago · System"."""

    health: AblagoHealthCoordinator
    counters: AblagoCounterCoordinator | None = None
    system: AblagoSystemCoordinator | None = None
    releases: AblagoReleaseCoordinator | None = None


def create_client(hass: HomeAssistant, data: dict[str, object]) -> AblagoClient:
    """Create a client that uses the shared Home Assistant session."""
    verify_ssl = bool(data.get(CONF_VERIFY_SSL, True))
    return AblagoClient(
        str(data[CONF_URL]),
        str(data[CONF_API_KEY]),
        session=async_get_clientsession(hass, verify_ssl),
        verify_ssl=verify_ssl,
    )


def _update_error(err: AblagoError) -> Exception:
    """Map an error of the client to what Home Assistant expects from a coordinator."""
    if isinstance(err, AblagoAuthError):
        # 401: key unknown, revoked or expired; 403: the key is of another level, or its person no longer
        # manages anything (system status). Both need a new key.
        return ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_api_key")
    if isinstance(err, AblagoSSLError):
        return UpdateFailed(translation_domain=DOMAIN, translation_key="ssl_error")
    if isinstance(err, AblagoConnectionError):
        return UpdateFailed(translation_domain=DOMAIN, translation_key="cannot_connect")
    return UpdateFailed(
        translation_domain=DOMAIN,
        translation_key="unexpected_response",
        translation_placeholders={"error": str(err)},
    )


class AblagoCounterCoordinator(DataUpdateCoordinator[Zaehlerstand]):
    """Fetch the counters of the person the API key belongs to."""

    config_entry: AblagoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AblagoConfigEntry, client: AblagoClient) -> None:
        """Initialize the counter coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name="Ablago counters",
            update_interval=UPDATE_INTERVAL_COUNTERS,
        )
        # The client keeps the last ETag, so unchanged counters come back as 304 without a body.
        self.client = client

    @override
    async def _async_update_data(self) -> Zaehlerstand:
        """Fetch the counters."""
        try:
            return await self.client.zaehler()
        except AblagoError as err:
            raise _update_error(err) from err


class AblagoHealthCoordinator(DataUpdateCoordinator[Gesundheit | None]):
    """Check whether Ablago is running.

    Never fails: an unreachable Ablago is the information here, so it becomes ``None`` (shown as disconnected)
    instead of an unavailable entity.
    """

    config_entry: AblagoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AblagoConfigEntry, client: AblagoClient) -> None:
        """Initialize the health coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name="Ablago health",
            update_interval=UPDATE_INTERVAL_HEALTH,
        )
        self.client = client

    @override
    async def _async_update_data(self) -> Gesundheit | None:
        """Fetch the health state."""
        try:
            return await self.client.gesundheit()
        except AblagoError as err:
            LOGGER.debug("Ablago at %s is not reachable: %s", self.client.adresse, err)
            return None


class AblagoSystemCoordinator(DataUpdateCoordinator[Betriebszustand]):
    """Fetch the system status: versions, backup and warnings (key level "system status", motom001/dms#1822)."""

    config_entry: AblagoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AblagoConfigEntry, client: AblagoClient) -> None:
        """Initialize the system coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name="Ablago system status",
            update_interval=UPDATE_INTERVAL_SYSTEM,
        )
        self.client = client

    @override
    async def _async_update_data(self) -> Betriebszustand:
        """Fetch the system status."""
        try:
            return await self.client.betriebszustand()
        except AblagoError as err:
            raise _update_error(err) from err


@dataclass(frozen=True, slots=True)
class Release:
    """The newest version of Ablago or of a package, as GitHub or the catalog name it."""

    version: str
    url: str | None = None
    summary: str | None = None


@dataclass
class Releases:
    """Newest versions; ``None`` or a missing package means: not known (yet)."""

    ablago: Release | None = None
    packages: dict[str, Release] = field(default_factory=dict)


def _version(tag: object) -> str | None:
    if not isinstance(tag, str) or not tag.strip():
        return None
    return tag.strip().removeprefix("v")


def _summary(text: object) -> str | None:
    if not isinstance(text, str) or not text.strip():
        return None
    text = text.strip()
    return text if len(text) <= SUMMARY_MAX else text[: SUMMARY_MAX - 1].rstrip() + "…"


def release_from_catalog(catalog: dict[str, Any], package_id: str) -> Release | None:
    """The current version of a package in a catalog; a package that moved names its old id under "ersetzt"."""
    entries = [p for p in catalog.get("pakete") or [] if isinstance(p, dict)]
    entry = next((p for p in entries if p.get("id") == package_id), None)
    if entry is None:
        moved = [p for p in entries if package_id in (p.get("ersetzt") or [])]
        entry = moved[0] if len(moved) == 1 else None
    if entry is None:
        return None
    version = _version(entry.get("aktuell"))
    if version is None:
        return None
    details = next(
        (v for v in entry.get("versionen") or [] if isinstance(v, dict) and _version(v.get("version")) == version),
        {},
    )
    changelog = details.get("changelog")
    url = changelog if isinstance(changelog, str) and changelog.startswith(("https://", "http://")) else None
    return Release(version=version, url=url, summary=None if url else _summary(changelog))


class AblagoReleaseCoordinator(DataUpdateCoordinator[Releases]):
    """Ask GitHub and the package catalogs for the newest versions, at most once a day.

    Ablago itself makes no outbound connection for this (decided with motom001/dms#1822). A failed request keeps the
    last known version instead of making the update entities unavailable.
    """

    config_entry: AblagoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AblagoConfigEntry, system: AblagoSystemCoordinator) -> None:
        """Initialize the release coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name="Ablago releases",
            update_interval=UPDATE_INTERVAL_RELEASES,
        )
        self.system = system
        self.session = async_get_clientsession(hass)

    async def _json(self, url: str) -> Any:
        async with self.session.get(
            url, headers={"Accept": "application/json"}, timeout=RELEASE_TIMEOUT, allow_redirects=True
        ) as response:
            response.raise_for_status()
            return await response.json(content_type=None)

    async def _ablago(self) -> Release | None:
        data = await self._json(GITHUB_LATEST_RELEASE)
        if not isinstance(data, dict) or (version := _version(data.get("tag_name"))) is None:
            return None
        url = data.get("html_url")
        return Release(version=version, url=url if isinstance(url, str) else None, summary=_summary(data.get("name")))

    @override
    async def _async_update_data(self) -> Releases:
        """Fetch the newest versions; keep what is known when a source does not answer."""
        old = self.data or Releases()
        new = Releases(ablago=old.ablago, packages=dict(old.packages))
        try:
            new.ablago = await self._ablago() or old.ablago
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            LOGGER.debug("GitHub did not tell the newest version of Ablago: %s", err)
        packages = (self.system.data.pakete if self.system.data else None) or ()
        catalogs = sorted({p.katalog for p in packages if p.katalog})
        results = await asyncio.gather(*(self._json(url) for url in catalogs), return_exceptions=True)
        for url, catalog in zip(catalogs, results, strict=True):
            if not isinstance(catalog, dict):
                LOGGER.debug("Package catalog %s did not answer: %s", url, catalog)
                continue
            for package in packages:
                if package.katalog == url and (release := release_from_catalog(catalog, package.id)):
                    new.packages[package.id] = release
        return new

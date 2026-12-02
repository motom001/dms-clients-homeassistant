"""Config flow for the Ablago integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from ablago import AblagoAuthError, AblagoClient, AblagoConnectionError, AblagoError, AblagoSSLError
import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL

from .const import CONF_KIND, DOMAIN, KIND_PERSON, KIND_SYSTEM, LOGGER, SYSTEM_TITLE
from .coordinator import create_client

STEP_USER_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_URL): str,
        probatio.Required(probatio.Secret(CONF_API_KEY)): str,
        probatio.Required(CONF_VERIFY_SSL, default=True): bool,
    }
)
STEP_REAUTH_DATA_SCHEMA = probatio.Schema({probatio.Required(probatio.Secret(CONF_API_KEY)): str})
# Home Assistant keeps URLs out of translated strings; the example comes in as a placeholder.
PLACEHOLDERS = {"example_url": "https://ablago.example.org"}


def _title(url: str) -> str:
    """Name a new entry after the host; users rename the device per person, e.g. to "Ablago · Lena"."""
    return urlsplit(url.strip()).netloc or url


class AblagoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Ablago.

    One entry per person: every person creates their own key of the level "counters only" in Ablago. A key of the
    level "system status" (motom001/dms#1822) sets up the device "Ablago · System" instead; the flow tells the two
    apart by trying them, nobody has to choose.
    """

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for address and key, then try them."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = {**user_input, CONF_URL: user_input[CONF_URL].strip().rstrip("/")}
            self._async_abort_entries_match({CONF_URL: user_input[CONF_URL], CONF_API_KEY: user_input[CONF_API_KEY]})
            errors, kind = await self._validate_input(user_input)
            if not errors:
                data = {**user_input, CONF_KIND: kind}
                title = SYSTEM_TITLE if kind == KIND_SYSTEM else _title(user_input[CONF_URL])
                return self.async_create_entry(title=title, data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, user_input),
            description_placeholders=PLACEHOLDERS,
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change address, key or certificate check of an existing entry."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = {**user_input, CONF_URL: user_input[CONF_URL].strip().rstrip("/")}
            self._async_abort_entries_match({CONF_URL: user_input[CONF_URL], CONF_API_KEY: user_input[CONF_API_KEY]})
            errors, _ = await self._validate_input(user_input, _kind(entry.data))
            if not errors:
                return self.async_update_reload_and_abort(entry, data={**user_input, CONF_KIND: _kind(entry.data)})

        suggested = user_input or {
            CONF_URL: entry.data[CONF_URL],
            CONF_VERIFY_SSL: entry.data.get(CONF_VERIFY_SSL, True),
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, suggested),
            description_placeholders=PLACEHOLDERS,
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Start reauth when Ablago rejects the key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for a new key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_API_KEY: user_input[CONF_API_KEY]}
            # The new key must not belong to another entry for the same Ablago (one entry per person).
            if any(
                other.entry_id != entry.entry_id
                and other.data.get(CONF_URL) == data[CONF_URL]
                and other.data.get(CONF_API_KEY) == data[CONF_API_KEY]
                for other in self._async_current_entries(include_ignore=False)
            ):
                return self.async_abort(reason="already_configured")
            errors, _ = await self._validate_input(data, _kind(entry.data))
            # The form only has the key; problems with the address are shown for the whole form.
            errors = {("base" if field == CONF_URL else field): error for field, error in errors.items()}
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_DATA_SCHEMA,
            description_placeholders={**PLACEHOLDERS, "url": entry.data[CONF_URL]},
            errors=errors,
        )

    async def _validate_input(self, data: dict[str, Any], kind: str | None = None) -> tuple[dict[str, str], str]:
        """Try address and key once; without ``kind``, find out what the key is for.

        The counters first (every key but "system status" may read them), then the system status. An existing entry
        keeps its kind: a key of the other level is turned down with a clear message.
        """
        try:
            client = create_client(self.hass, data)
        except ValueError:
            return {CONF_URL: "invalid_url"}, KIND_PERSON
        try:
            if kind == KIND_SYSTEM:
                return await _try_system(client), KIND_SYSTEM
            try:
                await client.zaehler()
            except AblagoAuthError as err:
                # 403: the key is valid, but of another level. A system status key is welcome only for a new entry.
                if err.status != 403 or kind == KIND_PERSON:
                    raise
                return await _try_system(client), KIND_SYSTEM
        except AblagoAuthError as err:
            if err.status == 403 and kind == KIND_PERSON:
                return {CONF_API_KEY: "counters_key_needed"}, KIND_PERSON
            return {CONF_API_KEY: "invalid_api_key"}, kind or KIND_PERSON
        except AblagoSSLError:
            return {CONF_URL: "ssl_error"}, kind or KIND_PERSON
        except AblagoConnectionError:
            return {CONF_URL: "cannot_connect"}, kind or KIND_PERSON
        except AblagoError as err:
            if err.status is not None and 300 <= err.status < 400:
                return {CONF_URL: "redirect"}, kind or KIND_PERSON
            return {CONF_URL: "not_ablago"}, kind or KIND_PERSON
        except Exception:
            LOGGER.exception("Unexpected exception while trying Ablago")
            return {"base": "unknown"}, kind or KIND_PERSON
        return {}, KIND_PERSON


def _kind(data: Mapping[str, Any]) -> str:
    """Entries from before the device "Ablago · System" are all counters of a person."""
    return str(data.get(CONF_KIND, KIND_PERSON))


async def _try_system(client: AblagoClient) -> dict[str, str]:
    """Fetch the system status once; a key of another level gets a clear message instead of "invalid key"."""
    try:
        await client.betriebszustand()
    except AblagoAuthError as err:
        if err.status == 403:
            return {CONF_API_KEY: "system_key_needed"}
        raise
    return {}

# Ablago for Home Assistant

[Deutsch](README.md) · **English**

The **Ablago** integration shows the counters of one person in [Ablago](https://github.com/motom001/dms) in [Home Assistant](https://www.home-assistant.io/): **new mail, to do and overdue**. Use them for dashboards and automations, for example a lamp that lights up when there is new mail, or a notification on your phone. People who manage Ablago can also add the device **"Ablago · System"**: updates for Ablago and its packages, the backup state and the warnings of the workbench.

It talks to Ablago through the library [`ablago`](https://pypi.org/project/ablago/) (source in [dms-clients](https://github.com/motom001/dms-clients/tree/main/python)) and is installed from the Home Assistant Marketplace (up to 2026.10 through [HACS](https://hacs.xyz/)). Home Assistant no longer accepts new integrations into its core; the Marketplace is the way for custom integrations.

Tested with Home Assistant 2026.10 and Ablago 0.304.3.

## What you get in Home Assistant

One device per person with these entities:

| Entity | Type | Meaning |
| --- | --- | --- |
| New mail | Sensor | Mail in the state "New" for this person or without a recipient |
| To do | Sensor | Folders under "To do" |
| Overdue | Sensor | The person's open deadlines, reminders and tasks dated before today |
| Last change | Sensor (timestamp) | When one of the counters last changed |
| New mail waiting | Binary sensor | On while "New mail" is above 0 |
| Connectivity | Binary sensor (diagnostic) | On while Ablago runs and its database answers |

A key of the level "counters only" gives nothing more: no titles, no senders, no content. While Ablago is unreachable, the counters are "unavailable" and "Connectivity" is off.

## Install

**From the Marketplace (Home Assistant 2026.11 and newer):**

1. In Home Assistant, open **Settings → Marketplace**.
2. Search for **Ablago**. If it is not listed (yet): **Add from link** and enter `https://github.com/motom001/dms-clients-homeassistant`. Home Assistant asks once for a GitHub connection for this; it only reads public information.
3. **Download**, then restart Home Assistant.

The Marketplace then offers new versions as updates.

**With HACS (up to Home Assistant 2026.10):** open HACS, **⋮ → Custom repositories**, add the same address with type **Integration**, search for **Ablago** and download it.

**By hand:** From the latest [release](https://github.com/motom001/dms-clients-homeassistant/releases/latest), download `ablago.zip` and unpack it into the folder `custom_components` of your Home Assistant configuration, so that `custom_components/ablago/manifest.json` is there. Then restart Home Assistant.

Home Assistant fetches the library `ablago` from PyPI on the first start.

## Set up

1. In Ablago: **My account → My devices → Connect a new device → Home: Home Assistant**, then **Create key**. The key has the level **"counters only"** right away and can only read the counters. Ablago shows it in full only this once, together with the address. (Before Ablago 0.355: **My account → Connections → API keys**, level "counters only".)
2. In Home Assistant: **Settings → Devices & services → Add integration → Ablago**.
3. Enter the **address** (as in the browser, e.g. `https://ablago.example.org`) and the **API key**. Leave "Verify certificate" on, except for a self-signed certificate in your home network.
4. Rename the new device after the person, e.g. "Ablago · Lena", and let Home Assistant rename the entity IDs as well. The key does not tell whom it belongs to, so the device is first named after the address.

**Several people:** Every person creates their own key in Ablago, and the integration is added once per person. Administrators cannot create keys for others, so every person decides whether their counters show up in Home Assistant.

**Without HTTPS:** If you reach Ablago in your home network only via `http://`, the key travels unencrypted. With "counters only" it reveals at most how much mail is waiting; HTTPS is still better.

**Key revoked or expired:** Home Assistant reports "Re-authentication required" and asks for a new key. Address and key can be changed at any time with **Reconfigure**, without removing the integration.

## Example automation

A notification as soon as there is new mail for Lena (entity IDs depend on the name of the entry):

```yaml
alias: New mail in Ablago
triggers:
  - trigger: state
    entity_id: binary_sensor.ablago_lena_new_mail_waiting
    from: "off"
    to: "on"
actions:
  - action: notify.mobile_app_lenas_phone
    data:
      title: Ablago
      message: >
        {{ states('sensor.ablago_lena_new_mail') }} new mail waiting.
```

## Ablago · System: updates, backup and warnings

People who manage Ablago can add a second device **"Ablago · System"** (Ablago 0.349 and newer). It needs its own key of the level **"system status"** and shows:

| Entity | Type | Meaning |
| --- | --- | --- |
| Ablago | Update | Installed version of Ablago and the newest on GitHub, with a link to the release notes |
| Package … | Update | For each installed package its version and the newest in the package catalog |
| Backup | Sensor (enum) | `ok`, `too_old`, `failed` or `none` |
| Last successful backup | Sensor (timestamp) | When the last backup succeeded |
| Critical messages | Sensor | Number of critical messages in the workbench; attribute `codes` lists them |
| Warnings | Sensor | Number of warnings; attribute `codes` |
| Notes | Sensor (diagnostic, disabled) | Number of notes; attribute `codes` |
| Connectivity | Binary sensor (diagnostic) | As on a person's device |

**What the key reads:** only versions, states and codes such as `sicherung.alt` or `mail` – no names, no addresses, no content. It reaches nothing else in Ablago, not even the mail of the person who created it. What the person manages is checked on every request: someone who only manages "Packages" gets no backup and no warnings from other areas; if they no longer manage anything, Home Assistant asks for re-authentication.

**Updates are display only:** nothing can be installed from Home Assistant. Update Ablago as usual (e.g. a new Docker image) and packages in the workbench under **Packages**. Home Assistant itself checks for newer versions, at most **once a day**: on GitHub (`api.github.com`, Ablago's latest release) and in the package catalog a package came from. Catalogs are fetched over `https://` only (also after a redirect), and at most 10 MB are read. Ablago itself connects nowhere for this.

**Set up:**

1. In Ablago: **My account → Connections → API keys**, create a key of the level **"system status"**. Only people who manage Ablago can choose it, and Ablago asks for the password once more.
2. In Home Assistant, as above, **Add integration → Ablago** with the address and this key. The integration detects the level and creates the device "Ablago · System".

The device asks every **5 minutes**; if nothing changed, Ablago answers with `304`.

**Example – message when the backup fails:**

```yaml
alias: Ablago backup failed
triggers:
  - trigger: state
    entity_id: sensor.ablago_system_backup
    to: failed
actions:
  - action: notify.mobile_app_lenas_phone
    data:
      title: Ablago
      message: >
        The backup failed. Last successful one:
        {{ states('sensor.ablago_system_last_successful_backup') }}
```

## Updates

A person's device asks **once a minute**. If nothing changed, Ablago answers with `304` and no body, which costs next to nothing. New mail shows up within a minute.

## Remove

**Settings → Devices & services → Ablago → entry → Delete**, then disconnect Home Assistant in Ablago under **My account → My devices**. A key you created yourself, including the "system status" key for "Ablago · System", is deleted under **My account → Connections → API keys**. Then in the Marketplace (or HACS) **Ablago → ⋮ → Remove**, or for a manual installation delete the folder `custom_components/ablago`.

## Development

```bash
pip install -r anforderungen-test.txt -r anforderungen-werkzeuge.txt   # Python 3.14 like Home Assistant
ruff format --check . && ruff check . && mypy
pytest -q -p no:sugar --cov=custom_components.ablago --cov-fail-under=100
```

Against a real Ablago: `ABLAGO_URL=… ABLAGO_SCHLUESSEL=… pytest -m ablago`. In CI, the image `dms-komplett` starts for this in the version from `ABLAGO_VERSION`; Home Assistant's `hassfest` check and the Marketplace check (`hacs/action`) run as well.

Code, comments and `strings.json` are in English, as Home Assistant requires for integrations. `translations/en.json` is a copy of `strings.json`, `translations/de.json` the German version; a test keeps the three in line. The status of Home Assistant's [quality scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/) is kept in `custom_components/ablago/quality_scale.yaml`.

## Contributing

Issues and pull requests are welcome. Anyone opening their first pull request agrees once to our [Contributor License Agreement (CLA)](https://github.com/motom001/dms-grundlagen/blob/main/mitmachen/cla.md); a bot asks for it in the pull request.

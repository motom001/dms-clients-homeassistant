# Ablago für Home Assistant

**Deutsch** · [English](README.en.md)

Die Integration **Ablago** zeigt in [Home Assistant](https://www.home-assistant.io/) die Zahlen einer Person aus [Ablago](https://github.com/motom001/dms): **neue Post, Zu erledigen und Überfälliges**. Damit lassen sich Dashboards und Automationen bauen, etwa eine Lampe, die bei neuer Post leuchtet, oder eine Benachrichtigung aufs Handy. Wer Ablago verwaltet, kann zusätzlich das Gerät **„Ablago · System“** einrichten: Updates für Ablago und die Pakete, den Stand der Sicherung und die Warnungen der Werkbank.

Sie spricht über die Bibliothek [`ablago`](https://pypi.org/project/ablago/) mit Ablago (Quelltext in [dms-clients](https://github.com/motom001/dms-clients/tree/main/python)) und wird über den Marktplatz von Home Assistant installiert (bis 2026.10 über [HACS](https://hacs.xyz/)). Home Assistant nimmt keine neuen Integrationen mehr in den Kern auf; der Marktplatz ist der Weg für eigene Integrationen.

Getestet mit Home Assistant 2026.10 und Ablago 0.304.3.

## Was du in Home Assistant bekommst

Je Person ein Gerät mit diesen Entitäten:

| Entität | Art | Bedeutung |
| --- | --- | --- |
| Neue Post | Sensor | Post im Stand „Neu“ für diese Person oder ohne Empfänger |
| Zu erledigen | Sensor | Mappen unter „Zu erledigen“ |
| Überfällig | Sensor | eigene offene Fristen, Erinnerungen und Aufgaben mit Datum vor heute |
| Letzte Änderung | Sensor (Zeitpunkt) | wann sich eine der Zahlen zuletzt geändert hat |
| Neue Post da | Binärer Sensor | an, solange „Neue Post“ größer als 0 ist |
| Konnektivität | Binärer Sensor (Diagnose) | an, solange Ablago läuft und die Datenbank antwortet |

Mehr gibt ein Schlüssel „nur Zähler“ nicht her: keine Titel, keine Absender, keine Inhalte. Ist Ablago nicht erreichbar, sind die Zahlen „nicht verfügbar“ und „Konnektivität“ ist aus.

## Installieren

**Über den Marktplatz (Home Assistant 2026.11 und neuer):**

1. In Home Assistant **Einstellungen → Marktplatz** öffnen.
2. Nach **Ablago** suchen. Steht Ablago (noch) nicht in der Liste: **Über Link hinzufügen** und `https://github.com/motom001/dms-clients-homeassistant` eintragen. Dafür fragt Home Assistant einmal nach einer Verbindung zu GitHub; sie liest nur Öffentliches.
3. **Herunterladen**, danach Home Assistant neu starten.

Neue Versionen bietet der Marktplatz dann selbst als Update an.

**Mit HACS (bis Home Assistant 2026.10):** HACS öffnen, **⋮ → Benutzerdefinierte Repositories**, dieselbe Adresse mit Typ **Integration** hinzufügen, nach **Ablago** suchen und herunterladen.

**Von Hand:** Am neuesten [Release](https://github.com/motom001/dms-clients-homeassistant/releases/latest) das Archiv `ablago.zip` herunterladen und in den Ordner `custom_components` deiner Home-Assistant-Konfiguration auspacken, sodass dort `custom_components/ablago/manifest.json` liegt. Danach Home Assistant neu starten.

Home Assistant lädt die Bibliothek `ablago` beim ersten Start selbst von PyPI.

## Einrichten

1. In Ablago: **Mein Konto → Meine Geräte → Neues Gerät verbinden → Zuhause: Home Assistant**, dann **Schlüssel erzeugen**. Der Schlüssel hat gleich die Stufe **„nur Zähler“** und kann nur die Zahlen lesen. Ablago zeigt ihn nur dieses eine Mal ganz, zusammen mit der Adresse. (Vor Ablago 0.355: **Mein Konto → Schnittstellen → API-Schlüssel**, Stufe „nur Zähler“.)
2. In Home Assistant: **Einstellungen → Geräte & Dienste → Integration hinzufügen → Ablago**.
3. **Adresse** (wie im Browser, z. B. `https://ablago.example.org`) und **API-Schlüssel** eintragen. „Zertifikat prüfen“ bleibt an, außer bei einem selbst signierten Zertifikat im Heimnetz.
4. Das neue Gerät nach der Person umbenennen, z. B. in „Ablago · Lena“, und Home Assistant die Entitäts-IDs gleich mit ändern lassen. Der Schlüssel verrät nicht, wem er gehört; deshalb heißt das Gerät zuerst wie die Adresse.

**Mehrere Personen:** Jede Person legt in Ablago ihren eigenen Schlüssel an, und die Integration wird für jede Person einmal hinzugefügt. Die Verwaltung kann keinen Schlüssel für andere erzeugen – so entscheidet jede Person selbst, ob ihre Zahlen in Home Assistant erscheinen.

**Ohne HTTPS:** Erreichst du Ablago im Heimnetz nur über `http://`, geht der Schlüssel unverschlüsselt durchs Netz. Bei „nur Zähler“ verrät er höchstens, wie viel Post da ist; besser ist trotzdem HTTPS.

**Schlüssel widerrufen oder abgelaufen:** Home Assistant meldet „Erneute Authentifizierung erforderlich“ und fragt nach einem neuen Schlüssel. Adresse und Schlüssel lassen sich jederzeit über **Neu konfigurieren** ändern, ohne die Integration zu löschen.

## Beispiel-Automation

Eine Benachrichtigung, sobald für Lena neue Post da ist (Entitäts-ID je nach Name des Eintrags):

```yaml
alias: Neue Post in Ablago
triggers:
  - trigger: state
    entity_id: binary_sensor.ablago_lena_neue_post_da
    from: "off"
    to: "on"
actions:
  - action: notify.mobile_app_lenas_handy
    data:
      title: Ablago
      message: >
        {{ states('sensor.ablago_lena_neue_post') }} neue Post wartet.
```

## Ablago · System: Updates, Sicherung und Warnungen

Für Personen, die Ablago verwalten, gibt es ein zweites Gerät **„Ablago · System“** (ab Ablago 0.349). Es braucht einen eigenen Schlüssel der Stufe **„Betriebszustand“** und zeigt:

| Entität | Art | Bedeutung |
| --- | --- | --- |
| Ablago | Update | installierte Version von Ablago und die neueste bei GitHub, mit Link zu den Release-Notizen |
| Paket … | Update | je installiertem Paket die Version und die neueste im Paketkatalog |
| Sicherung | Sensor (Auswahl) | `ok`, `too_old` (zu alt), `failed` (fehlgeschlagen) oder `none` (noch keine) |
| Letzte erfolgreiche Sicherung | Sensor (Zeitpunkt) | wann die letzte Sicherung gelungen ist |
| Kritische Meldungen | Sensor | Anzahl der kritischen Meldungen der Werkbank; Attribut `codes` nennt sie |
| Warnungen | Sensor | Anzahl der Warnungen; Attribut `codes` |
| Hinweise | Sensor (Diagnose, aus) | Anzahl der Hinweise; Attribut `codes` |
| Konnektivität | Binärer Sensor (Diagnose) | wie beim Gerät einer Person |

**Was der Schlüssel liest:** nur Versionen, Zustände und Codes wie `sicherung.alt` oder `mail` – keine Namen, keine Adressen, keine Inhalte. Er erreicht in Ablago nichts anderes, auch nicht die Post der Person, die ihn angelegt hat. Was die Person verwaltet, gilt bei jeder Abfrage neu: Wer nur „Pakete“ verwaltet, bekommt keine Sicherung und keine Warnungen aus anderen Bereichen; verwaltet sie nichts mehr, meldet Home Assistant „Erneute Authentifizierung erforderlich“.

**Updates nur zum Anzeigen:** Installieren lässt sich aus Home Assistant nichts. Ablago aktualisierst du wie gewohnt (z. B. neues Docker-Image), Pakete in der Werkbank unter **Pakete**. Ob es Neueres gibt, fragt Home Assistant selbst nach, höchstens **einmal am Tag**: bei GitHub (`api.github.com`, letztes Release von Ablago) und im Paketkatalog, aus dem ein Paket stammt. Kataloge ruft sie nur über `https://` ab (auch nach einer Weiterleitung) und liest höchstens 10 MB. Ablago selbst verbindet sich dafür nirgends hin.

**Einrichten:**

1. In Ablago: **Mein Konto → Schnittstellen → API-Schlüssel**, einen Schlüssel der Stufe **„Betriebszustand“** anlegen. Die Stufe gibt es nur für Personen, die verwalten, und Ablago fragt vorher noch einmal nach dem Passwort.
2. In Home Assistant wie oben **Integration hinzufügen → Ablago**, Adresse und diesen Schlüssel eintragen. Die Integration erkennt die Stufe selbst und legt das Gerät „Ablago · System“ an.

Das Gerät fragt alle **5 Minuten** nach; hat sich nichts geändert, antwortet Ablago mit `304`.

**Beispiel – Nachricht, wenn die Sicherung fehlschlägt:**

```yaml
alias: Ablago-Sicherung fehlgeschlagen
triggers:
  - trigger: state
    entity_id: sensor.ablago_system_sicherung
    to: failed
actions:
  - action: notify.mobile_app_lenas_handy
    data:
      title: Ablago
      message: >
        Die Sicherung ist fehlgeschlagen. Letzte erfolgreiche:
        {{ states('sensor.ablago_system_letzte_erfolgreiche_sicherung') }}
```

## Aktualisierung

Das Gerät einer Person fragt **einmal in der Minute** nach. Hat sich nichts geändert, antwortet Ablago mit `304` ohne Inhalt; das kostet fast nichts. Neue Post erscheint also spätestens nach einer Minute.

## Entfernen

**Einstellungen → Geräte & Dienste → Ablago → Eintrag → Löschen**, dann Home Assistant in Ablago unter **Mein Konto → Meine Geräte** trennen. Einen selbst angelegten Schlüssel, auch den mit „Betriebszustand“ für „Ablago · System“, löschst du unter **Mein Konto → Schnittstellen → API-Schlüssel**. Danach im Marktplatz (oder in HACS) **Ablago → ⋮ → Entfernen**, bei einer Installation von Hand den Ordner `custom_components/ablago` löschen.

## Entwickeln

```bash
pip install -r anforderungen-test.txt -r anforderungen-werkzeuge.txt   # Python 3.14 wie Home Assistant
ruff format --check . && ruff check . && mypy
pytest -q -p no:sugar --cov=custom_components.ablago --cov-fail-under=100
```

Gegen ein echtes Ablago: `ABLAGO_URL=… ABLAGO_SCHLUESSEL=… pytest -m ablago`. In der CI startet dafür das Image `dms-komplett` in der Version aus `ABLAGO_VERSION`; dazu laufen die Prüfung `hassfest` von Home Assistant und die Prüfung für den Marktplatz (`hacs/action`).

Code, Kommentare und `strings.json` sind auf Englisch, wie es Home Assistant für Integrationen verlangt. `translations/en.json` ist eine Kopie von `strings.json`, `translations/de.json` die deutsche Fassung; ein Test hält die drei gleich. Den Stand der [Qualitätsstufen](https://developers.home-assistant.io/docs/core/integration-quality-scale/) von Home Assistant führt `custom_components/ablago/quality_scale.yaml`.

## Mitmachen

Issues und Pull Requests sind willkommen. Wer zum ersten Mal einen Pull Request einreicht, stimmt einmalig dem [Contributor License Agreement (CLA)](https://github.com/motom001/dms-grundlagen/blob/main/mitmachen/cla.md) zu; ein Bot fragt im Pull Request danach.

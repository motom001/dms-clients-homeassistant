# Changelog

Änderungen der Integration für Home Assistant je Version. Ein Release bekommt den Tag `v<version>`. Bis 0.2.0 lag die Integration im Repository [dms-clients](https://github.com/motom001/dms-clients) (Tags `homeassistant-v<version>`).

## 0.4.0

- **Neues Gerät „Ablago · System“** für Personen, die Ablago verwalten (dms-clients #54), mit einem Schlüssel der Stufe „Betriebszustand“ (ab Ablago 0.349, dms #1822): Update-Entitäten für Ablago und jedes installierte Paket (nur Anzeige, ohne Installieren), Sensoren für Sicherung und letzte erfolgreiche Sicherung, Anzahl der kritischen Meldungen, Warnungen und Hinweise der Werkbank mit den Codes als Attribut. Die Integration erkennt die Stufe des Schlüssels beim Einrichten selbst.
- Neuere Versionen fragt Home Assistant selbst nach, höchstens einmal am Tag: bei GitHub für Ablago, im Paketkatalog für die Pakete. Kataloge nur über https (auch nach Weiterleitungen), höchstens 10 MB, Links zu Änderungen nur über https; im Log steht nur der Hostname des Katalogs. Ablago verbindet sich dafür nirgends hin.
- Pfad zum Schlüssel korrigiert: **Mein Konto → Schnittstellen → API-Schlüssel**.
- Bibliothek `ablago` 0.3.0.

## 0.3.1

- **Installation über den Marktplatz** von Home Assistant 2026.11 beschrieben (ersetzt HACS); HACS bleibt für ältere Versionen.
- Prüfung für den Marktplatz läuft zusätzlich jede Nacht.
- Kategorie „Dokumente & Fotos“ im Manifest: Im Marktplatz steht Ablago dort, wo man nach Dokumenten sucht.

## 0.3.0

- **Installation über HACS:** Die Integration hat ein eigenes Repository und lässt sich in HACS hinzufügen. HACS bietet neue Versionen dann selbst als Update an.
- Umgezogen aus dms-clients, mit der Git-Geschichte. Fehler und Wünsche bitte hier melden.

## 0.2.0

- **Neuer Schlüssel ohne Neueinrichtung, genauer:** Gehört der neue Schlüssel schon zu einem anderen Eintrag für dieselbe Ablago (z. B. der Schlüssel einer anderen Person), lehnt Home Assistant ihn ab, statt zwei Einträge mit demselben Schlüssel zu haben. Probleme mit der Adresse (nicht erreichbar, Zertifikat, Umleitung) zeigt das Formular jetzt verständlich an; vorher blieben sie im Formular ohne Adressfeld unsichtbar.
- Bibliothek `ablago` 0.2.0.

## 0.1.1

- **Logo von Ablago in Home Assistant** (Ordner `brand/`, Symbol und Logo hell und dunkel): Seit Home Assistant 2026.3 bringen eigene Integrationen ihr Logo selbst mit; vorher stand an ihrer Stelle ein Platzhalter.
- **Archiv `ablago.zip` am Release** zum Installieren von Hand: auspacken und den Ordner `ablago` nach `custom_components` legen.

## 0.1.0

Erste Fassung (#3, Stufe 1): die Zahlen einer Person als Sensoren, ohne Paket in Ablago und ohne Änderung an Ablago.

- **Einrichtung über die Oberfläche** mit Adresse, Schlüssel der Stufe „nur Zähler“ und „Zertifikat prüfen“. Der Schlüssel wird gleich ausprobiert. Je Person ein Eintrag mit eigenem Gerät.
- **Sensoren:** Neue Post, Zu erledigen, Überfällig, Letzte Änderung. **Binäre Sensoren:** „Neue Post da“ und, als Diagnose, „Konnektivität“ (Ablago läuft und die Datenbank antwortet).
- **Abfrage einmal in der Minute** mit `ETag`. Bei unverändertem Stand antwortet Ablago mit `304` ohne Inhalt.
- **Fehler verständlich:** nicht erreichbar, Zertifikat, Umleitung, keine Ablago unter der Adresse, Schlüssel abgelehnt. Bei einem abgelehnten Schlüssel fragt Home Assistant nach einem neuen; Adresse und Schlüssel lassen sich nachträglich ändern.
- Diagnose zum Herunterladen, ohne Adresse und Schlüssel.
- Texte Deutsch und Englisch.
- Getestet mit Home Assistant 2026.10 und Ablago 0.290.8, Bibliothek `ablago` 0.1.0.

# D0-Stromzähler (TCP) für Home Assistant

Liest einen Stromzähler mit optischer D0-Schnittstelle (IEC 62056-21, Klartext-OBIS) über einen Lesekopf an einem Seriell-Ethernet-Wandler aus – z. B. WIZnet WIZ110SR/WIZ750SR oder ein Rechner mit `ser2net`. Alles lokal, ohne Cloud und ohne MQTT.

## Voraussetzungen

- Zähler, der von sich aus Telegramme sendet (z. B. Hager eHZ, EMH, EasyMeter, Iskraemeco; typisch 1×/s).
- Lesekopf am Wandler, der die Daten unverändert per TCP weitergibt (TCP-Server-Modus, Standardport hier 5000).
- Viele Wandler erlauben **nur eine TCP-Verbindung gleichzeitig** – kein zweites Programm parallel verbinden.

## Installation über HACS

1. HACS öffnen, oben rechts ⋮ → **Benutzerdefinierte Repositorys**.
2. Die Adresse dieses Repositorys eintragen, Typ **Integration**, hinzufügen.
3. „D0-Stromzähler (TCP)“ herunterladen und Home Assistant neu starten.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → D0-Stromzähler (TCP)**, Host und Port des Wandlers eingeben.

Bei der Einrichtung wird ein Telegramm gelesen; der Zähler wird über seine Seriennummer erkannt, doppeltes Einrichten ist nicht möglich.

## Sensoren

Angelegt werden nur Werte, die der Zähler tatsächlich liefert:

| OBIS | Sensor | Einheit |
|---|---|---|
| 1.8.0 / 1.8.1 / 1.8.2 | Bezug (gesamt, Tarif 1, Tarif 2) | kWh, `total_increasing` |
| 2.8.0 / 2.8.1 / 2.8.2 | Einspeisung (gesamt, Tarif 1, Tarif 2) | kWh, `total_increasing` |
| 16.7.0 | Leistung | W |
| 96.5.5 | Statuswort (Diagnose) | – |

Gibt es nur Tarif 1, heißen die Sensoren schlicht „Bezug“ und „Einspeisung“. Die Zählerstände eignen sich direkt für das Energie-Dashboard.

## Verhalten

- Dauerhafte Verbindung; bei Abbruch neuer Versuch nach 5 s, steigend bis 120 s.
- Sensoren werden höchstens einmal pro Intervall aktualisiert (Option **Aktualisierung**, 1–300 s, Standard 10 s).
- Zählerstände dürfen nicht sinken – fehlerhaft gelesene Telegramme werden verworfen.
- Kommen länger als 60 s (bzw. 3 Intervalle) keine Daten, werden die Sensoren „nicht verfügbar“.

## Tests

```
pip install pytest
pytest tests
```

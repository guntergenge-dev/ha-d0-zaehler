"""Sensoren für die OBIS-Werte."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass)
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .config_flow import seriennummer
from .const import DOMAIN
from .hub import D0Hub


@dataclass(frozen=True, kw_only=True)
class D0Beschreibung(SensorEntityDescription):
    obis: tuple[str, ...]
    zahl: bool = True


def _energie(key, name, obis, icon):
    return D0Beschreibung(
        key=key, name=name, obis=obis, icon=icon,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=3)


SENSOREN = (
    _energie("bezug", "Bezug", ("1-0:1.8.0*255", "1.8.0"), "mdi:transmission-tower-import"),
    _energie("bezug_t1", "Bezug Tarif 1", ("1-0:1.8.1*255", "1.8.1"), "mdi:transmission-tower-import"),
    _energie("bezug_t2", "Bezug Tarif 2", ("1-0:1.8.2*255", "1.8.2"), "mdi:transmission-tower-import"),
    _energie("einspeisung", "Einspeisung", ("1-0:2.8.0*255", "2.8.0"), "mdi:transmission-tower-export"),
    _energie("einspeisung_t1", "Einspeisung Tarif 1", ("1-0:2.8.1*255", "2.8.1"), "mdi:transmission-tower-export"),
    _energie("einspeisung_t2", "Einspeisung Tarif 2", ("1-0:2.8.2*255", "2.8.2"), "mdi:transmission-tower-export"),
    D0Beschreibung(key="leistung", name="Leistung", obis=("1-0:16.7.0*255", "16.7.0"),
                   native_unit_of_measurement=UnitOfPower.WATT,
                   device_class=SensorDeviceClass.POWER,
                   state_class=SensorStateClass.MEASUREMENT),
    D0Beschreibung(key="status", name="Statuswort", obis=("1-0:96.5.5*255", "96.5.5"),
                   zahl=False, entity_category=EntityCategory.DIAGNOSTIC,
                   icon="mdi:information-outline"),
)


def _wert(werte: dict[str, str], obis: tuple[str, ...]) -> str | None:
    for k in obis:
        if k in werte:
            return werte[k].split("*")[0]
    return None


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    hub: D0Hub = entry.runtime_data
    nr = seriennummer(hub.werte) or entry.entry_id
    # Nur Sensoren anlegen, die der Zähler auch liefert.
    # Gibt es nur Tarif 1 (kein x.8.0), heißt der Sensor schlicht „Bezug“/„Einspeisung“.
    vorhanden = [b for b in SENSOREN if _wert(hub.werte, b.obis) is not None]
    keys = {b.key for b in vorhanden}
    geraet = DeviceInfo(
        identifiers={(DOMAIN, nr)}, name="Stromzähler",
        manufacturer=_hersteller(hub.werte.get("kennung", "")),
        model=hub.werte.get("kennung"), serial_number=nr,
        configuration_url=None)
    entitaeten = []
    for b in vorhanden:
        name = b.name
        if b.key.endswith("_t1") and b.key[:-3] not in keys and b.key[:-3] + "_t2" not in keys:
            name = b.name.replace(" Tarif 1", "")
        entitaeten.append(D0Sensor(hub, b, nr, geraet, name))
    async_add_entities(entitaeten)


def _hersteller(kennung: str) -> str | None:
    namen = {"HAG": "Hager", "EMH": "EMH", "ESY": "EasyMeter", "ISK": "Iskraemeco",
             "EBZ": "eBZ", "ITF": "Itron", "LGZ": "Landis+Gyr", "DZG": "DZG", "EFR": "EFR"}
    return namen.get(kennung[:3].upper(), kennung[:3] or None)


class D0Sensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: D0Hub, beschreibung: D0Beschreibung, nr: str, geraet: DeviceInfo, name) -> None:
        self.entity_description = beschreibung
        self._hub = hub
        self._attr_unique_id = f"{nr}_{beschreibung.key}"
        self._attr_device_info = geraet
        self._attr_name = name

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._hub.lauschen(self._neu))

    @callback
    def _neu(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self._hub.aktuell and _wert(self._hub.werte, self.entity_description.obis) is not None

    @property
    def native_value(self):
        roh = _wert(self._hub.werte, self.entity_description.obis)
        if roh is None or not self.entity_description.zahl:
            return roh
        try:
            return float(roh)
        except ValueError:
            return None

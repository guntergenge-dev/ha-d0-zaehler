"""D0-Stromzähler über TCP (z. B. Lesekopf an WIZnet/ser2net)."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import CONF_INTERVALL, STANDARD_INTERVALL
from .hub import D0Hub, ein_telegramm

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    host, port = entry.data[CONF_HOST], entry.data[CONF_PORT]
    try:
        erstes = await ein_telegramm(host, port)
    except Exception as err:  # noqa: BLE001
        raise ConfigEntryNotReady(f"{host}:{port} nicht erreichbar: {err}") from err
    hub = D0Hub(host, port, entry.options.get(CONF_INTERVALL, STANDARD_INTERVALL))
    hub.werte = erstes
    entry.runtime_data = hub
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    hub.starten(hass)
    entry.async_on_unload(entry.add_update_listener(_neu_laden))
    return True


async def _neu_laden(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    await entry.runtime_data.stoppen()
    return ok

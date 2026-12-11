"""Einrichtung über die Oberfläche."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback

from .const import CONF_INTERVALL, DOMAIN, STANDARD_INTERVALL, STANDARD_PORT
from .hub import ein_telegramm


def seriennummer(werte: dict[str, str]) -> str | None:
    for k in ("0-0:96.1.255*255", "1-0:0.0.0*255", "0-0:96.1.0*255", "96.1.255", "0.0.0"):
        if werte.get(k):
            return werte[k]
    return None


class D0ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        fehler = {}
        if user_input is not None:
            try:
                werte = await ein_telegramm(user_input[CONF_HOST], user_input[CONF_PORT])
            except Exception:  # noqa: BLE001
                fehler["base"] = "cannot_connect"
            else:
                nr = seriennummer(werte) or f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}"
                await self.async_set_unique_id(nr)
                self._abort_if_unique_id_configured(updates=user_input)
                return self.async_create_entry(title=f"Stromzähler {nr}", data=user_input)
        schema = vol.Schema({
            vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str,
            vol.Required(CONF_PORT, default=STANDARD_PORT): vol.Coerce(int),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=fehler)

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return D0OptionsFlow()


class D0OptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Required(CONF_INTERVALL, default=self.config_entry.options.get(
                CONF_INTERVALL, STANDARD_INTERVALL)): vol.All(vol.Coerce(int), vol.Range(min=1, max=300)),
        }))

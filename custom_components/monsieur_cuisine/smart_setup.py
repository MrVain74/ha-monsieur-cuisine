"""Configure a physically paired Smart in Home Assistant's administrator UI."""
from pathlib import Path

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import OptionsFlow
from homeassistant.helpers import selector

from .const import CONF_COMPANION_APP_ID, CONF_SMART_PAIRINGS, DOMAIN, PAIR_PANEL, PAIR_QR_FIELD
from .mcbridge.client import McApiError
from .mcbridge.smart import read_pairing_qr


async def register_pairing_panel(hass) -> None:
    """Serve the camera reader locally. Its submit uses HA's authenticated options API."""
    if "frontend" not in hass.config.components:
        return
    from homeassistant.components.panel_custom import async_register_panel

    from homeassistant.loader import async_get_integration
    # The version is part of the path, so browsers load new panel files (and their imports) after an update.
    version = (await async_get_integration(hass, DOMAIN)).version
    url = f"/monsieur-cuisine-assets/{version}"
    static_dir = str(Path(__file__).with_name("www"))
    if hasattr(hass.http, "async_register_static_paths"):
        from homeassistant.components.http import StaticPathConfig
        await hass.http.async_register_static_paths([StaticPathConfig(url, static_dir, False)])
    else:
        hass.http.register_static_path(url, static_dir, False)
    await async_register_panel(hass, PAIR_PANEL, "mc-smart-pairing",
                               module_url=f"{url}/pairing.js", require_admin=True)

    from .recipe_panel import register_commands
    register_commands(hass)
    await async_register_panel(hass, "mc-recipes", "mc-recipe-panel",
                               sidebar_title="Monsieur Cuisine", sidebar_icon="mdi:chef-hat",
                               module_url=f"{url}/recipes.js")


class SmartOptionsFlow(OptionsFlow):
    def __init__(self, entry) -> None:
        self._account = entry

    async def async_step_init(self, user_input=None):
        entry = self._account
        runtime = self.hass.data.get(DOMAIN, {}).get(entry.entry_id)
        if not runtime:
            return self.async_abort(reason="account_unavailable")
        errors = {}
        if user_input is not None:
            try:
                code = read_pairing_qr(user_input.get(PAIR_QR_FIELD, ""))
            except ValueError:
                errors["base"] = "invalid_qr"
            else:
                companion_id = entry.data[CONF_COMPANION_APP_ID]
                try:
                    credential = await runtime["client"].pair_smart(code)
                except McApiError:
                    errors["base"] = "pair_rejected"
                except (ValueError, aiohttp.ClientError, TimeoutError):
                    errors["base"] = "pair_unconfirmed"
                else:
                    if (self.hass.data.get(DOMAIN, {}).get(entry.entry_id) is not runtime
                            or entry.data[CONF_COMPANION_APP_ID] != companion_id):
                        return self.async_abort(reason="account_unavailable")
                    paired = dict(entry.data.get(CONF_SMART_PAIRINGS, {}))
                    paired[code["deviceID"]] = {"companion_id": companion_id, "token": credential}
                    self.hass.config_entries.async_update_entry(
                        entry, data={**entry.data, CONF_SMART_PAIRINGS: paired}
                    )
                    return self.async_create_entry(title="", data=dict(entry.options))
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(PAIR_QR_FIELD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                )
            }),
            errors=errors,
            description_placeholders={"scan_link": f"/{PAIR_PANEL}?flow_id={self.flow_id}"},
        )

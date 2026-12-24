"""Optionen: Sprache, unter der die App Einkaufsliste und Planer ablegt."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlow
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CONF_ACCOUNT_LANGUAGE, LANGUAGE_AUTO
from .mcbridge.locale import ACCOUNT_LANGUAGES


class McOptionsFlow(OptionsFlow):
    """Ein Feld; die Umstellung wirkt sofort und ohne neue Anmeldung."""

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={**self._entry.options, **user_input})

        auswahl = [SelectOptionDict(value=LANGUAGE_AUTO, label="Automatic")] + [
            SelectOptionDict(value=k, label=k) for k in ACCOUNT_LANGUAGES.values()
        ]
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(
                    CONF_ACCOUNT_LANGUAGE,
                    default=self._entry.options.get(CONF_ACCOUNT_LANGUAGE, LANGUAGE_AUTO),
                ): SelectSelector(SelectSelectorConfig(
                    options=auswahl, mode=SelectSelectorMode.DROPDOWN,
                    translation_key=CONF_ACCOUNT_LANGUAGE,
                )),
            }),
        )

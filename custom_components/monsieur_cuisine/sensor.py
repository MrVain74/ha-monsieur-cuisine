"""Sensoren: Rezeptanzahl (Abruf) und Live-Werte beim Kochen (Push)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_REGION, DATA_LIVE, DOMAIN, LIVE_MODEL
from .entity import McLiveEntity
from .mcbridge.steps import schritt_info


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    daten = hass.data[DOMAIN][entry.entry_id]
    coordinator = daten["coordinator"]
    live = daten[DATA_LIVE]

    entities: list[SensorEntity] = [McOwnRecipes(coordinator, entry.entry_id)]

    # Live-Werte nur für Geräte, deren Rahmen wir deuten können.
    for dev_id, dev in coordinator.data["devices"].items():
        if LIVE_MODEL not in (dev.get("modelName") or ""):
            continue
        entities += [
            McLiveCookState(live, dev_id),
            McKitchenStatus(live, dev_id),
            McLiveMode(live, dev_id, english=entry.data.get(CONF_REGION) == "CY"),
            McLiveTargetTemperature(live, dev_id),
            McLiveSpeed(live, dev_id),
            McLiveRemaining(live, dev_id),
            McLiveRecipe(live, dev_id),
            McLiveStep(live, dev_id),
            McRecipeRequest(live, dev_id),
        ]
    add(entities)


class McRecipeRequest(McLiveEntity, SensorEntity):
    """Show the last recipe prompt from this HA instance for this appliance."""
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["idle", "awaiting_confirmation", "accepted", "declined",
                     "no_reply", "request_failed", "delivery_unknown"]
    _attr_icon = "mdi:book-open-page-variant-outline"

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "recipe_request")
        self._device_id = device_id

    @property
    def available(self) -> bool:
        return True  # HA can report a timeout even while the Smart is offline.

    @property
    def native_value(self) -> str:
        request = self.coordinator.recipe_requests.by_device.get(self._device_id)
        return request.status if request else "idle"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        tracker = self.coordinator.recipe_requests
        attributes = tracker.connection_attributes(self._device_id)
        request = tracker.by_device.get(self._device_id)
        return {**attributes, "recipe_id": request.recipe_id, "started": request.started, "title": request.title} if request else attributes


class McOwnRecipes(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "own_recipes"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:chef-hat"

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_own_recipes"

    @property
    def native_value(self) -> int:
        return self.coordinator.data.get("own_recipes", 0)


class McLiveCookState(McLiveEntity, SensorEntity):
    """Was das Gerät gerade tut (aus ``commandType``)."""

    _attr_icon = "mdi:pot-steam"

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "cook_state")

    @property
    def native_value(self) -> str | None:
        if (st := self.status) is None:
            return None
        return st.command_type or None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if (st := self.status) is None:
            return {}
        # Nur Gesetztes zeigen – sonst stehen überall None herum.
        werte = {
            "automatic_step_end": self._device_id in self.coordinator.automatic_step_end,
            "notification_language": "en" if self.coordinator.config_entry.data.get(CONF_REGION) == "CY" else "de",
            "betriebsart": st.cook_mode,
            "vorheizen": st.is_preheat or None,
            "drehrichtung": st.direction,
            "waage": st.scale_active or None,
            "turbo": st.turbo_active or None,
            "rezept_id": st.recipe_id or None,
            "schritt": st.step_index,
            "schritte_gesamt": st.total_step_index,
            # Diagnose: woher die Werte kommen und was dabei auffiel.
            "quellen": ", ".join(st.sources) or None,
            "hinweise": ", ".join(st.problems) or None,
        }
        return {k: v for k, v in werte.items() if v is not None}


class McKitchenStatus(McLiveEntity, SensorEntity):
    """Recipe, current step and timer together on the native HA device page."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["prepare", "start", "running", "pause", "weighing", "preheating",
                     "step_done", "step_stop", "stop", "recipe_stop", "finished"]

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "kitchen_status")

    @property
    def native_value(self) -> str | None:
        return self.status.kitchen_state if self.status else None

    @property
    def extra_state_attributes(self) -> dict:
        if not (st := self.status):
            return {}
        step = schritt_info(self.coordinator.recipes.get(self._device_id),
                            st.serving_size_id, st.step_index)
        active = st.kitchen_state in {"start", "running", "pause", "preheating"}
        values = {
            "recipe": st.recipe_name, "step": st.step_index or None,
            "steps": step.get("schritte_gesamt", st.total_step_index),
            "instruction": step.get("text"),
            "remaining_seconds": st.remaining_seconds if active and st.is_countdown is True else None,
            "elapsed_seconds": st.elapsed_seconds if active and st.is_countdown is False else None,
            "direction": {"links": "left", "rechts": "right"}.get(st.direction),
            "last_usable_at": self.coordinator.last_usable.get(self._device_id),
        }
        return {key: value for key, value in values.items() if value is not None}


class McLiveTargetTemperature(McLiveEntity, SensorEntity):
    """Eingestellte Ziel-Temperatur (None = Heizung aus)."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "target_temperature")

    @property
    def native_value(self) -> int | None:
        return None if self.status is None else self.status.target_temp


class McLiveSpeed(McLiveEntity, SensorEntity):
    """Rührstufe. Halbstufen sind möglich, daher Dezimalwert."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:speedometer"
    _attr_suggested_display_precision = 1

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "speed")

    @property
    def native_value(self) -> float | None:
        return None if self.status is None else self.status.speed

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if (st := self.status) is None or st.speed_raw is None:
            return {}
        # Rohwert mitgeben: ob /2 richtig ist, lässt sich so im Betrieb prüfen.
        return {"rohwert": st.speed_raw}


class McLiveRemaining(McLiveEntity, SensorEntity):
    """Restzeit beim Countdown, verstrichene Zeit bei der Stoppuhr."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_icon = "mdi:timer-outline"

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "remaining_time")

    @property
    def native_value(self) -> int | None:
        if (st := self.status) is None:
            return None
        if st.is_countdown is False:
            return st.elapsed_seconds
        return st.remaining_seconds

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if (st := self.status) is None:
            return {}
        werte = {
            "zeitmodus": None if st.is_countdown is None
            else ("countdown" if st.is_countdown else "stoppuhr"),
            "gesamtzeit": st.total_seconds,
            "verstrichen": st.elapsed_seconds,
            "restzeit": st.remaining_seconds,
        }
        return {k: v for k, v in werte.items() if v is not None}


class McLiveMode(McLiveEntity, SensorEntity):
    """Betriebsart laut Gerät – bei Rezepten wechselt sie pro Schritt.

    Quelle ist **Byte 19** des Rahmens, nicht ``extraInfo.cookMode``: Beim
    Kneten schickte der Dienst dort einen Wert, der in keiner bekannten Tabelle
    vorkommt (124), während Byte 19 klar „kneten" sagte.
    """

    _english_modes = {
        "aus": "off", "manuell": "manual", "dämpfen": "steam", "braten": "saute",
        "kneten": "knead", "warmhalten": "keep_warm", "kochen": "boil",
        "sous-vide": "sous_vide", "auftauen": "defrost", "waage": "scale", "turbo": "turbo",
    }
    _attr_icon = "mdi:format-list-bulleted-type"

    def __init__(self, live, device_id: str, *, english: bool = False) -> None:
        super().__init__(live, device_id, "device_mode")
        self._english = english
        if english:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(self._english_modes.values())

    @property
    def native_value(self) -> str | None:
        if (st := self.status) is None:
            return None
        mode = st.device_mode or st.cook_mode
        return self._english_modes.get(mode) if self._english else mode

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if (st := self.status) is None:
            return {}
        werte = {"rohwert": st.device_mode_raw, "drehrichtung": st.direction}
        return {k: v for k, v in werte.items() if v is not None}


class McLiveRecipe(McLiveEntity, SensorEntity):
    """Name des laufenden Rezepts (leer beim manuellen Kochen)."""

    _attr_icon = "mdi:book-open-variant"

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "recipe")

    @property
    def native_value(self) -> str | None:
        return None if self.status is None else self.status.recipe_name

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if (st := self.status) is None:
            return {}
        werte = {"rezept_id": st.recipe_id or None, "bild": st.recipe_image,
                 "portionsgroesse_id": st.serving_size_id}
        return {k: v for k, v in werte.items() if v is not None}


class McLiveStep(McLiveEntity, SensorEntity):
    """Nummer des laufenden Rezeptschritts, mit Text aus den Rezeptdaten.

    Zustand ist die Nummer aus dem Live-Strom; Text und Gesamtzahl kommen aus
    dem Rezept, das der Coordinator bei Rezeptwechsel einmal nachlädt
    (``api/v2/recipes/{id}``). Die Portionsgröße wird dabei berücksichtigt –
    bei manchen Rezepten hat sie unterschiedlich viele Schritte.
    """

    _attr_icon = "mdi:format-list-numbered"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, live, device_id: str) -> None:
        super().__init__(live, device_id, "step")

    @property
    def native_value(self) -> int | None:
        if (st := self.status) is None or not st.step_index:
            return None
        return st.step_index

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if (st := self.status) is None:
            return {}
        werte = schritt_info(self.coordinator.recipes.get(self._device_id),
                             st.serving_size_id, st.step_index)
        # Der Strom liefert beim MC3.0 kein totalStepIndex; falls doch mal
        # eines kommt, nicht die Angabe aus dem Rezept überschreiben.
        if "schritte_gesamt" not in werte and st.total_step_index is not None:
            werte["schritte_gesamt"] = st.total_step_index
        return werte

"""Websocket commands for the dashboard card.

`solarsplit/day`: the 5-minute line of a day, its summary and the entity IDs the card
reads, by key. `solarsplit/entries`: the loaded entries, for the card's editor.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .metrics import SLOT_MINUTES, SLOTS_PER_DAY

TYPE_DAY = f"{DOMAIN}/day"
TYPE_ENTRIES = f"{DOMAIN}/entries"
# Entities the card reads next to the line, by their key (the entity IDs depend on the language).
METRIC_ENTITIES = (
    "solar_used_today", "avoidable_spill_today", "grid_with_sun_today", "solar_use", "objectives_met",
    "day_score", "savings_today", "curtailed_today",
)
LOOP_ENTITIES = ("budget", "assigned_power", "mode", "last_decision", "export_reason", "curtailment")
# The other entities of the loop, by key and platform.
OTHER_ENTITIES = {"active": "switch", "export_limited": "binary_sensor", "export": "select"}
# Entities of every load, by key and platform.
LOAD_ENTITIES = {
    "load_state": "sensor", "load_reason": "sensor", "on_today": "sensor", "objective_pending": "sensor",
    "objective_deadline": "sensor", "managed": "switch", "priority": "number", "request": "binary_sensor",
}


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the command (once, whatever the number of entries)."""
    websocket_api.async_register_command(hass, websocket_day)
    websocket_api.async_register_command(hass, websocket_entries)


def _loaded(hass: HomeAssistant) -> list[Any]:
    return [entry for entry in hass.config_entries.async_entries(DOMAIN) if entry.state is ConfigEntryState.LOADED]


@websocket_api.websocket_command({vol.Required("type"): TYPE_ENTRIES})
@callback
def websocket_entries(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the loaded entries: their ID and title."""
    connection.send_result(
        msg["id"], [{"entry_id": entry.entry_id, "title": entry.title} for entry in _loaded(hass)]
    )


@websocket_api.websocket_command({
    vol.Required("type"): TYPE_DAY,
    vol.Optional("entry_id"): str,  # the first loaded entry when missing
    vol.Optional("date"): str,  # local date, YYYY-MM-DD; today when missing
})
@callback
def websocket_day(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the line of a day: one entry per 5-minute slot of the local day, null where nothing was measured.

    Only today and the last day before it are kept. A date without a line gets an
    empty `slots` list; its `summary` is still sent while the day is in the history.
    `entities` and `managed_loads` let a card find every entity it reads from the entry,
    whatever the language they were named in.
    """
    if "entry_id" in msg:
        entry = hass.config_entries.async_get_entry(msg["entry_id"])
    else:
        entry = next(iter(_loaded(hass)), None)
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "SolarSplit entry not found or not loaded")
        return
    if "date" in msg:
        if (day := dt_util.parse_date(msg["date"])) is None:
            connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, "date must be YYYY-MM-DD")
            return
    else:
        day = dt_util.now().date()
    coordinator = entry.runtime_data
    metrics = coordinator.metrics
    date = day.isoformat()
    registry = er.async_get(hass)
    entities = {
        key: registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
        for key in (*METRIC_ENTITIES, *LOOP_ENTITIES)
    }
    for key, platform in OTHER_ENTITIES.items():
        entities[key] = registry.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
    managed_loads = []
    for load in coordinator.loads:
        found = {
            key: registry.async_get_entity_id(platform, DOMAIN, f"{load.id}_{key}")
            for key, platform in LOAD_ENTITIES.items()
        }
        managed_loads.append({
            "id": load.id, "name": load.name,
            "entities": {key: entity_id for key, entity_id in found.items() if entity_id is not None},
        })
    names = {**metrics.names, **{load.id: load.name for load in coordinator.loads}}
    slots = metrics.line(date)
    seen = {load_id for slot in slots if slot is not None for load_id in slot["loads"]}
    connection.send_result(msg["id"], {
        "entry_id": entry.entry_id,
        "title": entry.title,
        "date": date,
        "start": dt_util.start_of_local_day(day).isoformat(),
        "slot_minutes": SLOT_MINUTES,
        "slots_per_day": SLOTS_PER_DAY,
        "loads": {load_id: names.get(load_id, load_id) for load_id in sorted(seen)},
        "slots": slots,
        "summary": metrics.summary_of(date),
        "entities": {key: entity_id for key, entity_id in entities.items() if entity_id is not None},
        "managed_loads": managed_loads,
    })

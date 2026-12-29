"""An installation of 0.4.x loads unchanged: no migration and nothing lost.

``tests/fixtures/compat_0_4_0`` holds a config entry with every global setting
and four loads (a relay with a daily objective, an air conditioner learned
from its circuit, a regulable heater and an on-demand boolean), the memory it
saved after running (learned powers, the hourly surplus and base profiles, the
day's counters) and its entity, device and service names, all written by
0.4.0 with ``SOLARSPLIT_WRITE_COMPAT=1``. The current code must load them as
they are.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.solarsplit import const
from custom_components.solarsplit.const import DOMAIN

from .conftest import EXPORT, IMPORT

FIXTURE = Path(__file__).parent / "fixtures" / "compat_0_4_0"
NOW = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)
ENTRY_ID = "01KCOMPAT040SOLARSPLIT00000"
POOL = "switch.pool_pump"
AC = "climate.ac_living_room"
HEATER = "switch.water_heater"
TOWELS = "input_boolean.towel_rail"
CIRCUIT = "sensor.ac_circuit_power"
STATES = {
    POOL: ("off", {}),
    AC: ("off", {"hvac_modes": ["off", "cool", "heat"]}),
    HEATER: ("on", {}),
    TOWELS: ("off", {}),
    CIRCUIT: ("300", {"unit_of_measurement": "W"}),
    "sensor.pv_power": ("3200", {"unit_of_measurement": "W"}),
    "sensor.heater_power": ("900", {"unit_of_measurement": "W"}),
    "number.diverter_max_power": ("1600", {"min": 0, "max": 3500, "step": 50}),
    "select.diverter_mode": ("Auto", {"options": ["Off", "Auto", "Manual"]}),
    "sensor.diverter_duty": ("40", {"unit_of_measurement": "%"}),
    "input_boolean.home_active": ("on", {}),
    "input_boolean.zero_injection": ("off", {}),
    "binary_sensor.solar_production": ("on", {}),
    "input_select.pool_season": ("summer", {"options": ["summer", "winter"]}),
    "sensor.pool_hours_today": ("1.5", {"unit_of_measurement": "h"}),
    "input_boolean.cooling_allowed": ("on", {}),
}


def _read(name: str) -> Any:
    return json.loads((FIXTURE / name).read_text(encoding="utf-8"))


def _set_states(hass: HomeAssistant) -> None:
    hass.states.async_set(EXPORT, "1200", {"unit_of_measurement": "W"})
    hass.states.async_set(IMPORT, "0", {"unit_of_measurement": "W"})
    for entity_id, (state, attributes) in STATES.items():
        hass.states.async_set(entity_id, state, attributes)


def _load(subentry_id: str, name: str, entity: str, **data: Any) -> dict[str, Any]:
    return {
        "subentry_id": subentry_id,
        "subentry_type": "load",
        "title": name,
        "unique_id": entity,
        "data": {"name": name, "entity_id": entity, **data},
    }


def _entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="SolarSplit",
        entry_id=ENTRY_ID,
        unique_id=DOMAIN,
        data={
            "export_sensor": EXPORT,
            "import_sensor": IMPORT,
            "pv_sensor": "sensor.pv_power",
            "zero_injection_entity": "input_boolean.zero_injection",
            "global_condition": "input_boolean.home_active",
            "cycle_interval": 5,
            "safety_margin": 100,
            "smoothing_window": 0,
            "settle_time": 30,
            "on_margin": 100,
            "import_tolerance": 150,
            "shadow_mode": True,
            "stale_timeout": 0,
            "season_entity": "input_select.pool_season",
            "contracted_power": 9200,
            "grid_margin": 1000,
            "solar_forecast_entries": [],
            "base_load": 400,
            "solar_entity": "binary_sensor.solar_production",
            "maintenance_margin": 10,
            "solar_threshold": 100,
        },
        options={"safety_margin": 120, "settle_time": 20},
        subentries_data=[
            _load(
                "load_pool",
                "Pool",
                POOL,
                nominal_power=750,
                priority=1,
                min_on=5,
                min_off=5,
                on_delay=0,
                off_delay=0,
                seasons=["summer"],
                hours_sensor="sensor.pool_hours_today",
                min_hours=4,
                deadline="20:00:00",
                window_start="10:00:00",
                window_end="17:00:00",
                min_priority=1,
                target_hours=8,
                day_start="00:00:00",
            ),
            _load(
                "load_ac",
                "Living room",
                AC,
                nominal_power=1500,
                priority=3,
                min_on=0,
                min_off=0,
                on_delay=0,
                off_delay=0,
                hvac_mode="cool",
                circuit_sensor=CIRCUIT,
                condition_entity="input_boolean.cooling_allowed",
                condition_state="on",
                respect_manual=True,
                urgency_priority=1,
            ),
            _load(
                "load_heater",
                "Water heater",
                HEATER,
                nominal_power=1600,
                priority=2,
                min_on=0,
                min_off=0,
                on_delay=0,
                off_delay=0,
                load_type="regulable",
                power_sensor="sensor.heater_power",
                limit_entity="number.diverter_max_power",
                mode_entity="select.diverter_mode",
                auto_state="Auto",
                limit_min=0,
                limit_max=1600,
                limit_threshold=100,
                limit_interval=30,
                output_entity="sensor.diverter_duty",
            ),
            _load(
                "load_towels",
                "Towel rail",
                TOWELS,
                nominal_power=300,
                priority=4,
                min_on=0,
                min_off=0,
                on_delay=0,
                off_delay=0,
                on_demand=True,
                auto_manage=True,
                manage_at="06:00:00",
                respect_global_condition=True,
            ),
        ],
    )


async def _start(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config.async_set_time_zone("Europe/Madrid")
    _set_states(hass)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _config(entry: MockConfigEntry) -> dict[str, Any]:
    return {
        "entry_id": entry.entry_id,
        "domain": entry.domain,
        "title": entry.title,
        "unique_id": entry.unique_id,
        "version": entry.version,
        "minor_version": entry.minor_version,
        "data": dict(entry.data),
        "options": dict(entry.options),
        "subentries": sorted(
            (
                {
                    "subentry_id": sub.subentry_id,
                    "subentry_type": sub.subentry_type,
                    "title": sub.title,
                    "unique_id": sub.unique_id,
                    "data": dict(sub.data),
                }
                for sub in entry.subentries.values()
            ),
            key=lambda sub: sub["subentry_id"],
        ),
    }


def _names(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return {
        "entities": sorted(
            [entity.entity_id, entity.unique_id, entity.platform, entity.config_subentry_id]
            for entity in entities
        ),
        "devices": sorted(sorted(map(list, device.identifiers)) for device in devices),
        "services": sorted(hass.services.async_services_for_domain(DOMAIN)),
    }


@pytest.mark.skipif(not os.environ.get("SOLARSPLIT_WRITE_COMPAT"), reason="writes the fixture")
async def test_write_the_fixture(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    """Run once with the released version to write ``compat_0_4_0``."""
    freezer.move_to(NOW - timedelta(hours=3))
    entry = _entry()
    await _start(hass, entry)
    coordinator = entry.runtime_data

    async def run(seconds: int, export: float, circuit: float) -> None:
        for _ in range(seconds // 5):
            hass.states.async_set(EXPORT, str(export), {"unit_of_measurement": "W"})
            hass.states.async_set(CIRCUIT, str(circuit), {"unit_of_measurement": "W"})
            freezer.tick(timedelta(seconds=5))
            await coordinator.async_refresh()
            await hass.async_block_till_done()

    # Three hours of surplus, and the air conditioner switched by hand three
    # times: its power is learned from the circuit (300 W base, 900 W more).
    for _ in range(3):
        await run(30, 1800, 300)
        hass.states.async_set(AC, "cool", STATES[AC][1])
        await run(15, 1800, 3300)
        await run(65, 1800, 1200)
        hass.states.async_set(AC, "off", STATES[AC][1])
        await run(65, 1800, 300)
        freezer.tick(timedelta(minutes=55))
    freezer.move_to(NOW)
    await run(10, 1500, 300)
    assert coordinator.memory["load_ac"].learned
    assert coordinator.profile.days
    await coordinator.async_save_memory()
    stored = hass_storage[f"{DOMAIN}.{ENTRY_ID}"]
    FIXTURE.mkdir(parents=True, exist_ok=True)
    payloads = {"config_entry.json": _config(entry), "store.json": stored, "names.json": _names(hass, entry)}
    for name, payload in payloads.items():
        (FIXTURE / name).write_text(
            json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
        )


def _assert_profile(loaded: dict[str, Any], saved: dict[str, Any], now: datetime) -> None:
    """The same hourly profile, but for the reading the first cycle adds to this hour."""
    assert set(loaded) == set(saved)
    current = (now.date().isoformat(), now.hour)
    for day, hours in saved.items():
        for hour, cell in enumerate(hours):
            if (day, hour) == current:
                assert 0 <= loaded[day][hour][1] - cell[1] <= 1
                assert loaded[day][hour][0] >= cell[0]
            else:
                assert loaded[day][hour] == cell, (day, hour)


async def test_entry_and_store_of_0_4_0_load_unchanged(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    config = _read("config_entry.json")
    saved = _read("store.json")
    hass_storage[saved["key"]] = json.loads(json.dumps(saved))
    freezer.move_to(datetime.fromtimestamp(saved["data"]["saved_at"], UTC))
    entry = MockConfigEntry(
        **{key: value for key, value in config.items() if key != "subentries"},
        subentries_data=config["subentries"],
    )
    await _start(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    # No migration: the entry and its loads are as they were saved...
    assert _config(entry) == config
    # ... and every key of them is still one the code reads.
    known = {value for name, value in vars(const).items() if name.startswith("CONF_") and isinstance(value, str)}
    known.add(CONF_NAME)
    assert set(config["data"]) - known == set()
    assert set(config["options"]) - known == set()
    for sub in config["subentries"]:
        assert set(sub["data"]) - known == set(), sub["title"]

    # The same store key and version, and the memory read back as it was saved.
    assert saved["key"] == f"{DOMAIN}.{config['entry_id']}"
    coordinator = entry.runtime_data
    data = saved["data"]
    now = datetime.fromtimestamp(data["saved_at"], UTC).astimezone(dt_util.get_default_time_zone())
    _assert_profile(coordinator.profile.days, data["surplus"], now)
    _assert_profile(coordinator.base.days, data["base"], now)
    assert coordinator.active == data["active"]
    assert coordinator.last_action == data["last_action"]
    assert set(coordinator.memory) == set(data["loads"])
    for load_id, memory in data["loads"].items():
        restored = coordinator._memory_data()["loads"][load_id]
        for key in ("learned", "learned_at", "managed", "today", "on_today", "day_on", "target_done"):
            assert restored[key] == memory[key], (load_id, key)

    # Saved again at once: the same version and sections.
    await coordinator.async_save_memory()
    again = hass_storage[saved["key"]]
    assert again["version"] == saved["version"]
    assert again.get("minor_version") == saved.get("minor_version")
    # 0.5.1 adds the label_id of the label it gives the entities and 0.8.0 the day's count of
    # switches to the backup grid sensor, 0.12.0 the export control and 0.13.0 the domains of the
    # participants it has had a session with; nothing else changes.
    assert set(again["data"]) == set(data) | {
        "label_id", "grid", "last_switch", "export", "participants", "correction",
    }
    assert again["data"]["label_id"] == "surplus_management"
    assert set(again["data"]["loads"]) == set(data["loads"])

    # The same entities, unique IDs, devices and services; 0.5.2 only adds the Reserved
    # surplus sensor of the loop device, 0.6.0 its Coordination sensor, 0.8.0 its Grid
    # source sensor and 0.10.0 the sensors of the day's metrics (Savings today only with
    # a buy price sensor, which this installation has not). 0.12.0 adds the export sensors:
    # this installation has an entity that tells when the export is limited. 0.13.0 adds
    # the Acknowledge safety stop button of every load SolarSplit switches.
    names, before = _names(hass, entry), _read("names.json")
    added = [entity for entity in names["entities"] if entity not in before["entities"]]
    buttons = [unique_id for _, unique_id, _, _ in added if unique_id.endswith("_acknowledge_stop")]
    assert sorted(buttons) == sorted(
        f"{load.id}_acknowledge_stop" for load in coordinator.loads if load.switched
    )
    assert sorted(unique_id for _, unique_id, _, _ in added if unique_id not in buttons) == sorted(
        f"{config['entry_id']}_{key}" for key in (
            "coordination", "grid_source", "reserved_surplus", "solar_used_today", "avoidable_spill_today",
            "grid_with_sun_today", "solar_use", "objectives_met", "day_score",
            "export_limited", "export_reason", "curtailment", "curtailed_today",
        )
    )
    names["entities"] = [entity for entity in names["entities"] if entity not in added]
    assert names == before

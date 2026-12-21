"""Maintenance window: a maintenance entity, and devices of loads unavailable or restarted."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.solarsplit.const import (
    CONF_BUY_PRICE_SENSOR,
    CONF_CIRCUIT_SENSOR,
    CONF_DEADLINE,
    CONF_MAINTENANCE_ENTITY,
    CONF_MIN_HOURS,
    CONF_OFF_DELAY,
    CONF_ON_DELAY,
    CONF_PV_SENSOR,
)
from custom_components.solarsplit.maintenance import (
    MAX_OUTAGE,
    SOURCE_ENTITY,
    SOURCE_RESTART,
    SOURCE_UNAVAILABLE,
    UPTIME_BOOT,
    Device,
    MaintenanceTracker,
)

from .test_coordinator import (
    ENTRY_ID,
    POOL,
    _cycle,
    _entity,
    _load,
    _setup,
    _sid,
    _state,
)
from .test_objectives import BUY, _at, _set_prices

MARGIN = 600.0
SCRIPT = "script.esphome_update_all_esphome_devices"
PV = "sensor.pv_power"
UPTIME = "sensor.pool_pump_uptime"
FOUNTAIN = "switch.fountain"


# Without Home Assistant


def test_entity_on_and_the_margin_after() -> None:
    tracker = MaintenanceTracker(margin=MARGIN)
    assert tracker.update(0, False, {}) is None
    window = tracker.update(10, True, {})
    assert window.source == SOURCE_ENTITY and window.until is None
    window = tracker.update(70, False, {})  # the script ends; devices restart after it
    assert window.source == SOURCE_ENTITY and window.until == 70 + MARGIN
    assert tracker.update(70 + MARGIN - 1, False, {}) is not None
    assert tracker.update(70 + MARGIN, None, {}) is None  # an unusable entity is off
    assert tracker.overlaps(50, 60) and not tracker.overlaps(0, 5)


def test_every_window_blocks_decisions_whatever_opened_it() -> None:
    tracker = MaintenanceTracker(margin=MARGIN)
    assert tracker.update(10, True, {}).blocking  # from the first cycle it is on
    assert tracker.update(70, False, {}).blocking  # and through the margin
    assert tracker.update(70 + MARGIN, False, {}) is None
    # A device that drops off or restarts blocks too, while it is away and through its margin.
    tracker.update(1000, False, {"ac": Device(True, 500)})
    window = tracker.update(1010, False, {"ac": Device(False)})
    assert window.source == SOURCE_UNAVAILABLE and window.blocking
    window = tracker.update(1020, False, {"ac": Device(True, 3)})
    assert window.blocking and window.until == 1020 + MARGIN
    assert tracker.update(1030, True, {"ac": Device(True, 13)}).blocking
    assert tracker.update(1040, False, {"ac": Device(True, 23)}).blocking  # the margins still run
    assert tracker.update(1040 + MARGIN, False, {"ac": Device(True, 623)}) is None
    # Away for longer than an outage lasts: no window any more, the loop goes on without that load.
    tracker.update(5000, False, {"ac": Device(False)})
    assert tracker.update(5000 + MAX_OUTAGE, False, {"ac": Device(False)}).blocking
    assert tracker.update(5001 + MAX_OUTAGE, False, {"ac": Device(False)}) is None


def test_device_unavailable_and_back_within_15_minutes() -> None:
    tracker = MaintenanceTracker(margin=MARGIN)
    tracker.update(0, None, {"water_heater": Device(True)})
    window = tracker.update(10, None, {"water_heater": Device(False)})
    assert (window.source, window.until, window.devices) == (SOURCE_UNAVAILABLE, None, ("water_heater",))
    window = tracker.update(200, None, {"water_heater": Device(True)})
    assert window.until == 200 + MARGIN
    assert tracker.update(200 + MARGIN, None, {"water_heater": Device(True)}) is None


def test_device_unavailable_for_longer_is_an_outage() -> None:
    tracker = MaintenanceTracker(margin=MARGIN)
    tracker.update(0, None, {"water_heater": Device(False)})
    assert tracker.update(MAX_OUTAGE, None, {"water_heater": Device(False)}) is not None
    assert tracker.update(MAX_OUTAGE + 1, None, {"water_heater": Device(False)}) is None
    assert tracker.update(MAX_OUTAGE + 100, None, {"water_heater": Device(True)}) is None  # no margin either


def test_restart_by_uptime() -> None:
    tracker = MaintenanceTracker(margin=MARGIN)
    tracker.update(0, None, {"ac": Device(True, 30000)})
    assert tracker.update(5, None, {"ac": Device(True, 30005)}) is None
    window = tracker.update(10, None, {"ac": Device(True, 3)})  # seconds since boot went back
    assert (window.source, window.until) == (SOURCE_RESTART, 10 + MARGIN)
    # A boot time that moves forward is a restart too
    tracker.update(20, None, {"pump": Device(True, 1_000_000, UPTIME_BOOT)})
    window = tracker.update(30, None, {"pump": Device(True, 1_000_025, UPTIME_BOOT)})
    assert window.devices == ("ac", "pump")


# Inside Home Assistant


async def test_script_running_and_the_margin_after(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
    hass.states.async_set(SCRIPT, "off")
    entry = await _setup(hass, **{CONF_MAINTENANCE_ENTITY: SCRIPT, CONF_PV_SENSOR: PV})
    coordinator = entry.runtime_data
    sensor = _entity(hass, f"{entry.entry_id}_maintenance", "binary_sensor")
    coordinator.base.days.clear()
    coordinator.profile.days.clear()

    hass.states.async_set(SCRIPT, "on")  # the script updates every ESPHome device
    await _cycle(hass, entry, export=1000)
    state = hass.states.get(sensor)
    assert state.state == "on" and state.attributes["source"] == "entity" and state.attributes["until"] is None
    decision = hass.states.get(_entity(hass, f"{entry.entry_id}_last_decision"))
    assert decision.attributes["maintenance"] == "entity"
    assert coordinator.base.days == {} and coordinator.profile.days == {}  # nothing learned

    freezer.tick(timedelta(minutes=1))
    hass.states.async_set(SCRIPT, "off")  # it ends; the devices restart after it
    await _cycle(hass, entry, export=1000)
    state = hass.states.get(sensor)
    assert state.state == "on" and state.attributes["until"] is not None
    freezer.tick(timedelta(minutes=9, seconds=59))
    await _cycle(hass, entry, export=1000)
    assert hass.states.get(sensor).state == "on" and coordinator.base.days == {}

    freezer.tick(timedelta(seconds=1))
    await _cycle(hass, entry, export=1000)
    assert hass.states.get(sensor).state == "off"
    assert coordinator.base.known(dt_util.now().hour)  # learning again
    assert float(_state(hass, entry, "budget")) == 900  # decisions as always


def _device_with_uptime(hass: HomeAssistant, uptime: str) -> None:
    """The pool pump's ESPHome device, with its switch and its uptime sensor."""
    config = MockConfigEntry(domain="esphome")
    config.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config.entry_id, identifiers={("esphome", "pool_pump")}, name="pool_pump"
    )
    entities = er.async_get(hass)
    for domain, object_id in (("switch", "pool_pump"), ("sensor", "pool_pump_uptime")):
        entities.async_get_or_create(
            domain, "esphome", object_id, config_entry=config, device_id=device.id, suggested_object_id=object_id
        )
    hass.states.async_set(UPTIME, uptime)


async def test_restart_detected_by_the_uptime_sensor(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _device_with_uptime(hass, "2026-11-22T20:12:36+00:00")  # boot time
    entry = await _setup(hass, loads=[_load("Pool", POOL, 750, 1, **{CONF_CIRCUIT_SENSOR: "sensor.circuit"})])
    sensor = _entity(hass, f"{entry.entry_id}_maintenance", "binary_sensor")
    await _cycle(hass, entry)
    assert hass.states.get(sensor).state == "off"

    hass.states.async_set(UPTIME, dt_util.utcnow().isoformat())  # it rebooted after its update
    await _cycle(hass, entry)
    state = hass.states.get(sensor)
    assert state.state == "on" and state.attributes["source"] == "restart"
    assert state.attributes["devices"] == ["pool_pump"]
    freezer.tick(timedelta(minutes=10))
    await _cycle(hass, entry)
    assert hass.states.get(sensor).state == "off"


async def test_device_unavailable_briefly_is_maintenance_and_its_hours_are_not_counted(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=10))
    _device_with_uptime(hass, "100")
    entry = await _setup(hass, pool="on", loads=[_load("Pool", POOL, 750, 1)])
    sensor = _entity(hass, f"{entry.entry_id}_maintenance", "binary_sensor")
    freezer.tick(timedelta(minutes=30))
    await _cycle(hass, entry, export=1000)

    hass.states.async_set(POOL, "unavailable")  # the OTA update
    freezer.tick(timedelta(minutes=5))
    await _cycle(hass, entry, export=1000)
    assert hass.states.get(sensor).attributes["source"] == "unavailable"
    freezer.tick(timedelta(minutes=5))
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry, export=1000)
    # 30 min on, 10 min unknown (not counted), on again since
    assert float(_state(hass, entry, "on_today", POOL)) == pytest.approx(0.5, abs=0.01)
    assert hass.states.get(sensor).state == "on"  # the margin after it came back
    freezer.tick(timedelta(minutes=30))
    await _cycle(hass, entry, export=1000)
    assert float(_state(hass, entry, "on_today", POOL)) == pytest.approx(1.0, abs=0.01)
    assert hass.states.get(sensor).state == "off"


async def test_no_maintenance_without_entity_or_device_events(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    await _cycle(hass, entry)
    state = hass.states.get(_entity(hass, f"{entry.entry_id}_maintenance", "binary_sensor"))
    assert state.state == "off" and state.attributes["source"] is None


@pytest.mark.parametrize(("script", "learned"), [("on", 0), ("off", 1)])
async def test_circuit_jumps_are_not_learned_during_maintenance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, script: str, learned: int
) -> None:
    circuit = "sensor.circuit"
    hass.states.async_set(SCRIPT, script)
    hass.states.async_set(circuit, "300", {"unit_of_measurement": "W"})
    entry = await _setup(
        hass, loads=[_load("Pool", POOL, 750, 1, **{CONF_CIRCUIT_SENSOR: circuit})],
        **{CONF_MAINTENANCE_ENTITY: SCRIPT},
    )
    for _ in range(5):
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry)
    hass.states.async_set(POOL, "on")
    hass.states.async_set(circuit, "1100", {"unit_of_measurement": "W"})
    for _ in range(15):
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry)
    assert len(entry.runtime_data.memory[next(iter(entry.subentries))].learned) == learned


# No decision during maintenance


def _decision(hass: HomeAssistant) -> tuple[str, str]:
    state = hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision"))
    return state.state, state.attributes["reason"]


async def test_on_delay_met_as_maintenance_starts_switches_nothing(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A real case: maintenance from 10:05 (the script, then its 10 min margin, until 10:20) and
    the pool pump switched on at 10:07, its on delay met with the script already running."""
    _at(freezer, 10 + 4 / 60)
    hass.states.async_set(SCRIPT, "off")
    entry = await _setup(
        hass, shadow=False, loads=[_load("Pool", POOL, 750, 1, **{CONF_ON_DELAY: 60})],
        **{CONF_MAINTENANCE_ENTITY: SCRIPT},
    )
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=1000)  # 10:04: surplus, the on delay starts
    assert _state(hass, entry, "load_reason", POOL) == "on_delay"

    _at(freezer, 10 + 5 / 60)
    hass.states.async_set(SCRIPT, "on")  # 10:05: the script starts; no device has failed yet
    await _cycle(hass, entry, export=1000)  # the 60 s are met in this very cycle
    assert switch_on == []
    assert _decision(hass) == ("none", "maintenance")
    assert _state(hass, entry, "load_reason", POOL) == "maintenance"
    assert _state(hass, entry, "load_state", POOL) == "waiting"
    window = hass.states.get(_entity(hass, f"{ENTRY_ID}_maintenance", "binary_sensor"))
    assert window.state == "on" and window.attributes["blocking"] is True
    assert entry.runtime_data.memory[next(iter(entry.subentries))].on_since is None  # the delay is reset

    _at(freezer, 10 + 7 / 60)  # 10:07, when it was switched on
    await _cycle(hass, entry, export=1000)
    assert switch_on == []

    _at(freezer, 10 + 10 / 60)
    hass.states.async_set(SCRIPT, "off")  # the script ends: the margin runs until 10:20
    await _cycle(hass, entry, export=1000)
    _at(freezer, 10 + 19 / 60 + 55 / 3600)
    await _cycle(hass, entry, export=1000)
    assert switch_on == [] and _decision(hass) == ("none", "maintenance")

    _at(freezer, 10 + 20 / 60)  # the window is over: the on delay starts from scratch
    await _cycle(hass, entry, export=1000)
    assert switch_on == [] and _state(hass, entry, "load_reason", POOL) == "on_delay"
    _at(freezer, 10 + 20 / 60 + 55 / 3600)
    await _cycle(hass, entry, export=1000)
    assert switch_on == []
    _at(freezer, 10 + 21 / 60)
    await _cycle(hass, entry, export=1000)
    assert [c.data["entity_id"] for c in switch_on] == [POOL]


async def test_grid_fill_waits_for_the_end_of_maintenance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    # 1 h before 07:00, with 05:00 the cheapest hour, and the devices updated from 05:00 to 05:05.
    _at(freezer, 5)
    _set_prices(hass, {5: 0.04})
    hass.states.async_set(SCRIPT, "on")
    entry = await _setup(
        hass, shadow=False, loads=[_load("Pool", POOL, 530, 3, **{CONF_MIN_HOURS: 1, CONF_DEADLINE: "07:00:00"})],
        **{CONF_MAINTENANCE_ENTITY: SCRIPT, CONF_BUY_PRICE_SENSOR: BUY},
    )
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, imp=300)
    assert switch_on == [] and _decision(hass) == ("none", "maintenance")
    assert _state(hass, entry, "load_reason", POOL) == "maintenance"

    _at(freezer, 5 + 5 / 60)
    hass.states.async_set(SCRIPT, "off")
    await _cycle(hass, entry, imp=300)
    _at(freezer, 5 + 14 / 60)
    await _cycle(hass, entry, imp=300)
    assert switch_on == []  # still inside the margin

    # The objective has not failed: the hour is still pending, and the plan fills it afterwards.
    assert float(_state(hass, entry, "objective_pending", POOL)) == 1
    _at(freezer, 5 + 15 / 60)
    await _cycle(hass, entry, imp=300)
    assert [c.data["entity_id"] for c in switch_on] == [POOL]
    assert _decision(hass)[1] == "grid_fill"


async def test_a_load_that_is_on_stays_on_during_maintenance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(SCRIPT, "off")
    entry = await _setup(
        hass, shadow=False, loads=[_load("Pool", POOL, 750, 1, **{CONF_OFF_DELAY: 30})],
        **{CONF_MAINTENANCE_ENTITY: SCRIPT},
    )
    switch_on = async_mock_service(hass, "switch", "turn_on")
    switch_off = async_mock_service(hass, "switch", "turn_off")
    await _cycle(hass, entry, export=1000)
    assert len(switch_on) == 1
    hass.states.async_set(POOL, "on")
    entry.runtime_data.last_action = None  # past the settle time

    hass.states.async_set(SCRIPT, "on")
    for _ in range(12):  # a cloud for a minute: the off delay would have run out
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry, imp=900)
    assert switch_off == [] and _state(hass, entry, "load_reason", POOL) == "maintenance"

    hass.states.async_set(SCRIPT, "off")
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, imp=900)  # the margin starts
    assert switch_off == []
    freezer.tick(timedelta(minutes=10))
    await _cycle(hass, entry, imp=900)  # the window is over: the off delay starts now
    assert switch_off == [] and _state(hass, entry, "load_reason", POOL) == "off_delay"
    freezer.tick(timedelta(seconds=30))
    await _cycle(hass, entry, imp=900)
    assert [c.data["entity_id"] for c in switch_off] == [POOL]


async def test_a_device_restart_stops_decisions_until_its_margin_ends(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """No maintenance entity: the restart of a load's device alone holds every switch, on or off."""
    _device_with_uptime(hass, "2026-11-22T20:12:36+00:00")
    hass.states.async_set(FOUNTAIN, "off")
    entry = await _setup(
        hass, shadow=False, loads=[_load("Pool", POOL, 750, 1), _load("Fountain", FOUNTAIN, 900, 2)],
    )
    switch_on = async_mock_service(hass, "switch", "turn_on")
    switch_off = async_mock_service(hass, "switch", "turn_off")
    hass.states.async_set(FOUNTAIN, "on")
    entry.runtime_data.memory[_sid(FOUNTAIN)].commanded = True  # SolarSplit switched it on earlier
    await _cycle(hass, entry)  # the surplus just covers it
    assert switch_on == [] and switch_off == []

    hass.states.async_set(UPTIME, dt_util.utcnow().isoformat())  # the pump's device rebooted
    await _cycle(hass, entry, export=1000)  # surplus for the pump: it would go on
    window = hass.states.get(_entity(hass, f"{ENTRY_ID}_maintenance", "binary_sensor"))
    assert window.state == "on" and window.attributes["source"] == "restart"
    assert window.attributes["blocking"] is True
    assert switch_on == [] and _decision(hass) == ("none", "maintenance")
    assert hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision")).attributes["maintenance"] == "restart"
    assert _state(hass, entry, "load_reason", POOL) == "maintenance"

    freezer.tick(timedelta(minutes=5))
    await _cycle(hass, entry, imp=2000)  # no surplus at all: the other load would go off
    assert switch_off == [] and _decision(hass) == ("none", "maintenance")
    assert _state(hass, entry, "load_reason", FOUNTAIN) == "maintenance"

    freezer.tick(timedelta(minutes=5))  # the margin is over
    await _cycle(hass, entry, imp=2000)
    assert [c.data["entity_id"] for c in switch_off] == [FOUNTAIN]
    assert hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision")).attributes["maintenance"] is None


async def test_a_device_unavailable_stops_decisions_while_it_is_maintenance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A device that drops off holds every switch; after an outage's length it no longer does."""
    _device_with_uptime(hass, "2026-11-22T20:12:36+00:00")
    hass.states.async_set(FOUNTAIN, "off")
    entry = await _setup(
        hass, shadow=False, loads=[_load("Pool", POOL, 750, 1), _load("Fountain", FOUNTAIN, 900, 2)],
    )
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry)
    hass.states.async_set(POOL, STATE_UNAVAILABLE)
    await _cycle(hass, entry, export=1200)  # surplus for the other load
    decision = hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision"))
    assert (decision.state, decision.attributes["reason"]) == ("none", "maintenance")
    assert decision.attributes["maintenance"] == "unavailable" and switch_on == []
    freezer.tick(timedelta(seconds=MAX_OUTAGE + 5))
    await _cycle(hass, entry, export=1200)  # an outage, not maintenance: the loop goes on without the pump
    assert [c.data["entity_id"] for c in switch_on] == [FOUNTAIN]

"""The memory and the metrics are really written: every 5 minutes with changes, and at once when it matters."""

import copy
from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.solarsplit.const import CONF_MIN_ENTITY, CONF_MIN_HOURS, DOMAIN

from .test_coordinator import (
    ENTRY_ID,
    POOL,
    _cycle,
    _entity,
    _load,
    _morning,
    _setup,
    _sid,
)

MEMORY = f"{DOMAIN}.{ENTRY_ID}"
METRICS = f"{DOMAIN}.{ENTRY_ID}.metrics"
MINIMUM = "input_number.pool_hours"


def _pump(**extra: Any) -> dict[str, Any]:
    return _load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 2, **extra})


async def _flush(hass: HomeAssistant) -> None:
    """Let the writes that were asked for reach the disk, as the event loop does at once."""
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _start(hass: HomeAssistant, **kwargs: Any) -> MockConfigEntry:
    entry = await _setup(hass, **kwargs)
    await _flush(hass)
    return entry


async def _run(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any],
    seconds: int, export: float = 0, key: str = MEMORY,
) -> list[float]:
    """A cycle every 5 s for `seconds`; the times at which `key` was found written again."""
    writes = []
    before = copy.deepcopy(hass_storage.get(key))
    for step in range(seconds // 5):
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry, export=export + step % 7)  # the readings move a little, as real ones do
        await _flush(hass)
        if hass_storage.get(key) != before:
            writes.append(dt_util.utcnow().timestamp())
            before = copy.deepcopy(hass_storage[key])
    return writes


async def test_the_memory_is_written_every_five_minutes_not_every_cycle(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    entry = await _start(hass, loads=[_pump()])
    assert MEMORY in hass_storage  # the first cycle writes what it found
    start = dt_util.utcnow().timestamp()
    writes = await _run(hass, entry, freezer, hass_storage, 16 * 60)
    assert len(writes) == 3  # 16 minutes of cycles every 5 s: three writes, not 192
    gaps = [b - a for a, b in zip([start, *writes], writes, strict=False)]
    assert all(295 <= gap <= 305 for gap in gaps), gaps
    assert hass_storage[MEMORY]["data"]["saved_at"] == writes[-1]


async def test_nothing_is_written_while_nothing_changes(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    entry = await _start(hass, loads=[_pump()])
    hass.states.async_set("sensor.export", "unavailable")  # no grid reading: nothing is learned
    hass.states.async_set("sensor.import", "unavailable")
    await entry.runtime_data.async_refresh()
    await _flush(hass)
    saved = copy.deepcopy(hass_storage[MEMORY])
    for _ in range(150):  # 12.5 minutes
        freezer.tick(timedelta(seconds=5))
        await entry.runtime_data.async_refresh()
        await _flush(hass)
    assert hass_storage[MEMORY] == saved


async def test_an_important_change_is_written_at_once(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    hass.states.async_set(MINIMUM, "2")
    entry = await _start(hass, loads=[_pump(**{CONF_MIN_ENTITY: MINIMUM})])
    load = _sid(POOL)
    assert await _run(hass, entry, freezer, hass_storage, 60) == []

    def saved() -> dict[str, Any]:
        return hass_storage[MEMORY]["data"]["loads"][load]

    # A load switches on: written in that cycle.
    hass.states.async_set(POOL, "on")
    assert len(await _run(hass, entry, freezer, hass_storage, 5)) == 1
    assert saved()["last_seen"] is True
    assert await _run(hass, entry, freezer, hass_storage, 60) == []
    # ...and off, by something else: the block is written at once too.
    entry.runtime_data.shadow = False
    hass.states.async_set(POOL, "off")
    assert len(await _run(hass, entry, freezer, hass_storage, 5)) == 1
    assert saved()["last_seen"] is False and saved()["switched_off"] is True
    assert saved()["on_today"] > 0  # the minute it ran is not lost
    # Its objective changes.
    hass.states.async_set(MINIMUM, "3")
    assert len(await _run(hass, entry, freezer, hass_storage, 5)) == 1
    # Manage and the master switch are written when they are used.
    entry.runtime_data.set_managed(load, False)
    await _flush(hass)
    assert saved()["managed"] is False
    entry.runtime_data.set_active(False)
    await _flush(hass)
    assert hass_storage[MEMORY]["data"]["active"] is False
    # The day changes.
    freezer.move_to(dt_util.start_of_local_day() + timedelta(days=1, seconds=-10))
    await _run(hass, entry, freezer, hass_storage, 5)
    yesterday = dt_util.now().date().isoformat()
    assert saved()["today"] == yesterday
    assert len(await _run(hass, entry, freezer, hass_storage, 5)) == 1
    assert saved()["today"] == dt_util.now().date().isoformat() != yesterday


async def test_a_restart_without_a_clean_stop_recovers_what_was_saved(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    entry = await _start(hass, pool="on", loads=[_pump()])
    await _run(hass, entry, freezer, hass_storage, 40 * 60, export=300)
    hass.states.async_set(POOL, "off")  # it ran for 40 minutes
    await _run(hass, entry, freezer, hass_storage, 10 * 60, export=300)
    # The power goes: nothing is written on the way out. What is on disk is all there is.
    crashed = {key: copy.deepcopy(hass_storage[key]) for key in (MEMORY, METRICS)}
    await _run(hass, entry, freezer, hass_storage, 60, export=300)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    hass_storage.update(crashed)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    memory = entry.runtime_data.memory[_sid(POOL)]
    assert memory.last_seen is False and abs(memory.on_today - 40 * 60) <= 5
    on_today = float(hass.states.get(_entity(hass, f"{_sid(POOL)}_on_today")).state)
    pending = float(hass.states.get(_entity(hass, f"{_sid(POOL)}_objective_pending")).state)
    assert abs(on_today - 40 / 60) < 0.01 and abs(pending - 80 / 60) < 0.01  # its hours are not made again
    assert entry.runtime_data.profile.days  # nor is what was learned lost
    # The metrics lost five minutes at the most.
    used = hass.states.get(_entity(hass, f"{ENTRY_ID}_solar_used_today"))
    assert 0.53 * 35 / 60 <= float(used.state) <= 0.53 * 40 / 60 + 0.001


async def test_the_metrics_are_written_once_per_slot_with_changes(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    entry = await _start(hass, pool="on", loads=[_pump()])
    writes = await _run(hass, entry, freezer, hass_storage, 16 * 60, export=300, key=METRICS)
    assert len(writes) == 3
    local = [dt_util.as_local(dt_util.utc_from_timestamp(time)) for time in writes]
    assert all(time.minute % 5 == 0 and time.second == 0 for time in local), local  # as each slot closes
    # The day change is a new slot: written in the first cycle after midnight.
    freezer.move_to(dt_util.start_of_local_day() + timedelta(days=1, seconds=-10))
    await _run(hass, entry, freezer, hass_storage, 5, export=300, key=METRICS)
    (midnight,) = await _run(hass, entry, freezer, hass_storage, 5, export=300, key=METRICS)
    assert hass_storage[METRICS]["data"]["day"]["date"] == dt_util.now().date().isoformat()
    assert dt_util.as_local(dt_util.utc_from_timestamp(midnight)).hour == 0


async def test_both_are_written_when_home_assistant_stops(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    entry = await _start(hass, pool="on", loads=[_pump()])
    await _run(hass, entry, freezer, hass_storage, 7 * 60, export=300)
    before = {key: copy.deepcopy(hass_storage[key]) for key in (MEMORY, METRICS)}
    hass.set_state(CoreState.stopping)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    hass.bus.async_fire("homeassistant_final_write")
    await hass.async_block_till_done()
    assert hass_storage[MEMORY]["data"]["saved_at"] == dt_util.utcnow().timestamp()
    assert hass_storage[MEMORY] != before[MEMORY] and hass_storage[METRICS] != before[METRICS]
    assert hass_storage[METRICS]["data"]["day"]["measured_s"] == 7 * 60

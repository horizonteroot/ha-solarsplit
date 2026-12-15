"""The external switch-off block: what counts as one, when it ends and how the user is told."""

from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.solarsplit.const import (
    CONF_AUTO_MANAGE,
    CONF_CLEAR_BLOCK,
    CONF_DAY_START,
    CONF_DEADLINE,
    CONF_MIN_HOURS,
    DOMAIN,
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

ISSUE = f"load_switched_off_{_sid(POOL)}"


def _pump(**extra: Any) -> dict[str, Any]:
    """A pool pump of 530 W that must run 2 h before 17:00."""
    return _load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 2, CONF_DEADLINE: "17:00:00", **extra})


async def _start(hass: HomeAssistant, freezer: FrozenDateTimeFactory, moment: str, **extra: Any) -> MockConfigEntry:
    await hass.config.async_set_time_zone("Europe/Madrid")
    freezer.move_to(moment)
    return await _setup(hass, shadow=False, loads=[_pump(**extra)])


async def _manage(hass: HomeAssistant, on: bool) -> None:
    """What the Manage switch does: it changes the load and runs a cycle at once.

    Not through the switch service, which the tests replace to see what SolarSplit switches.
    """
    coordinator = hass.config_entries.async_get_entry(ENTRY_ID).runtime_data
    coordinator.set_managed(_sid(POOL), on)
    await coordinator.async_refresh()
    await hass.async_block_till_done()


def _issue(hass: HomeAssistant) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, ISSUE)


def _attributes(hass: HomeAssistant) -> dict[str, Any]:
    return hass.states.get(_entity(hass, f"{_sid(POOL)}_load_state")).attributes


async def _block(hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory) -> list:
    """SolarSplit switches the pump on with surplus and something else switches it off a minute later."""
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=1000)
    assert len(switch_on) == 1
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry, export=500)
    freezer.tick(timedelta(minutes=1))
    hass.states.async_set(POOL, "off")
    await _cycle(hass, entry, export=1000)
    assert _state(hass, entry, "load_reason", POOL) == "switched_off"
    return switch_on


# ----------------------------------------------------------------------
# Including a load again adopts its current state
# ----------------------------------------------------------------------


async def test_switch_off_while_unmanaged_seen_after_manage_is_back_does_not_block(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Something else takes the pump for 30 minutes and gives it back in the same instant it stops it."""
    entry = await _start(hass, freezer, "2026-12-09 20:22:41+01:00")
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _manage(hass, False)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_state", POOL) == "unmanaged"

    freezer.move_to("2026-12-09 20:52:41+01:00")
    hass.states.async_set(POOL, "off")
    await _manage(hass, True)  # in the same tick, before any cycle sees the pump off
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _state(hass, entry, "load_state", POOL) != "blocked"
    assert _issue(hass) is None
    assert float(_state(hass, entry, "on_today", POOL)) == pytest.approx(0.5)  # its run still counts

    # The next day it is planned and gets its hours: with surplus, and from the grid before the deadline.
    freezer.move_to("2026-12-10 11:00:00+01:00")
    await _cycle(hass, entry, export=1000)
    assert [c.data["entity_id"] for c in switch_on] == [POOL]


async def test_minimum_is_filled_from_the_grid_after_a_handover(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, freezer, "2026-12-09 20:22:41+01:00")
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _manage(hass, False)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry)
    freezer.move_to("2026-12-09 20:52:41+01:00")
    hass.states.async_set(POOL, "off")
    await _manage(hass, True)
    await _cycle(hass, entry)

    freezer.move_to("2026-12-10 15:10:00+01:00")  # no sun: the last two hours before 17:00 are bought
    await _cycle(hass, entry, imp=300)
    assert [c.data["entity_id"] for c in switch_on] == [POOL]
    assert _state(hass, entry, "load_reason", POOL).startswith("grid_fill")


async def test_switch_off_right_after_manage_is_back_does_not_block(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The same handover in the other order: Manage on, and the pump off a millisecond later."""
    entry = await _start(hass, freezer, "2026-12-09 20:22:41+01:00")
    await _manage(hass, False)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry)

    freezer.move_to("2026-12-09 20:52:41+01:00")
    await _manage(hass, True)
    freezer.tick(timedelta(milliseconds=1))
    hass.states.async_set(POOL, "off")
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _state(hass, entry, "load_state", POOL) != "blocked"
    assert entry.runtime_data.memory[_sid(POOL)].switched_off is False
    assert _issue(hass) is None


async def test_handover_of_15_december_does_not_block(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A two-hour boost with Manage off; the pump stops at 17:14:20 and Manage is back 19 s later.

    Cycles saw the pump off in between. Nothing that happened while the load was not
    managed is an external switch-off, whatever the time between the two changes.
    """
    entry = await _start(hass, freezer, "2026-12-15 15:10:00+01:00")
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=1000)  # SolarSplit had switched it on itself
    assert len(switch_on) == 1
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry, export=500)
    freezer.move_to("2026-12-15 15:14:19+01:00")
    await _manage(hass, False)
    await _cycle(hass, entry)

    freezer.move_to("2026-12-15 17:14:20+01:00")
    hass.states.async_set(POOL, "off")
    for _ in range(3):  # cycles every 5 s see it off, still not managed
        await _cycle(hass, entry)
        freezer.tick(timedelta(seconds=5))
    freezer.move_to("2026-12-15 17:14:39+01:00")
    await _manage(hass, True)
    for _ in range(4):
        await _cycle(hass, entry)
        freezer.tick(timedelta(seconds=5))
    memory = entry.runtime_data.memory[_sid(POOL)]
    assert memory.switched_off is False and memory.commanded is None
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _attributes(hass)["blocked_since"] is None
    assert _issue(hass) is None


async def test_auto_manage_handover_does_not_block(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Manage again automatically: the switch-off that brings Manage back is not an external one."""
    entry = await _start(hass, freezer, "2026-12-09 20:22:41+01:00", **{CONF_AUTO_MANAGE: True})
    await _manage(hass, False)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry)
    freezer.tick(timedelta(minutes=30))
    hass.states.async_set(POOL, "off")
    for _ in range(2):
        await _cycle(hass, entry)
        freezer.tick(timedelta(seconds=5))
    memory = entry.runtime_data.memory[_sid(POOL)]
    assert memory.managed is True and memory.switched_off is False
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"


async def test_managed_load_switched_off_externally_still_blocks(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Regression: the protection is as it was, also for a load that was included again earlier."""
    entry = await _start(hass, freezer, "2026-12-09 12:00:00+01:00")
    await _manage(hass, False)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry)
    await _manage(hass, True)
    await _cycle(hass, entry, export=1000)  # adopted on
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"

    freezer.tick(timedelta(minutes=10))
    hass.states.async_set(POOL, "off")  # a safety cut, with Manage on all along
    switch_on = async_mock_service(hass, "switch", "turn_on")
    for _ in range(3):
        await _cycle(hass, entry, export=3000)
        freezer.tick(timedelta(minutes=10))
    assert _state(hass, entry, "load_state", POOL) == "blocked"
    assert _state(hass, entry, "load_reason", POOL) == "switched_off"
    assert switch_on == []


async def test_including_a_load_that_is_on_adopts_it(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _start(hass, freezer, "2026-12-09 12:00:00+01:00")
    await _manage(hass, False)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry, export=1000)
    await _manage(hass, True)
    await _cycle(hass, entry, export=1000)
    memory = entry.runtime_data.memory[_sid(POOL)]
    assert _state(hass, entry, "load_state", POOL) == "on"  # not manual
    assert _state(hass, entry, "load_reason", POOL) not in ("manual", "switched_off")
    assert memory.last_seen is True and memory.commanded is None
    assert memory.night_on is False and memory.switched_off is False


async def test_including_a_load_that_cannot_be_read_adopts_what_it_shows_first(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, freezer, "2026-12-09 12:00:00+01:00")
    await _manage(hass, False)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry)
    hass.states.async_set(POOL, "unavailable")
    await _manage(hass, True)
    await _cycle(hass, entry)
    freezer.tick(timedelta(minutes=1))
    hass.states.async_set(POOL, "off")
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"


# ----------------------------------------------------------------------
# The block ends with the day, and the user is told
# ----------------------------------------------------------------------


async def test_block_lasts_the_day_and_ends_at_the_day_change(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, freezer, "2026-12-09 13:59:00+01:00")
    switch_on = await _block(hass, entry, freezer)  # blocked at 14:00
    assert _state(hass, entry, "load_state", POOL) == "blocked"
    attributes = _attributes(hass)
    assert dt_util.parse_datetime(attributes["blocked_since"]) == dt_util.parse_datetime("2026-12-09 14:00:00+01:00")
    assert dt_util.parse_datetime(attributes["blocked_until"]) == dt_util.parse_datetime("2026-12-10 00:00:00+01:00")
    issue = _issue(hass)
    assert issue is not None and issue.severity is ir.IssueSeverity.WARNING and issue.is_fixable is False
    assert issue.translation_key == "load_switched_off"
    assert issue.translation_placeholders == {
        "load": "Pool", "since": "2026-12-09 14:00", "until": "2026-12-10 00:00",
    }

    freezer.move_to("2026-12-09 23:59:55+01:00")
    await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "load_reason", POOL) == "switched_off"
    assert len(switch_on) == 1 and _issue(hass) is not None

    freezer.move_to("2026-12-10 00:00:00+01:00")
    await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _state(hass, entry, "load_state", POOL) not in ("blocked", "manual")
    assert len(switch_on) == 2  # managed again: switched on with the surplus
    assert _issue(hass) is None
    assert _attributes(hass)["blocked_since"] is None and _attributes(hass)["blocked_until"] is None


async def test_block_ends_at_the_start_of_the_objective_day(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, freezer, "2026-12-09 13:59:00+01:00", **{CONF_DAY_START: "06:00:00"})
    await _block(hass, entry, freezer)
    assert dt_util.parse_datetime(_attributes(hass)["blocked_until"]) == dt_util.parse_datetime(
        "2026-12-10 06:00:00+01:00"
    )
    freezer.move_to("2026-12-10 05:59:00+01:00")
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_reason", POOL) == "switched_off"
    freezer.move_to("2026-12-10 06:00:01+01:00")
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _issue(hass) is None


async def test_block_is_kept_across_days_with_the_option_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, freezer, "2026-12-09 13:59:00+01:00", **{CONF_CLEAR_BLOCK: False})
    switch_on = await _block(hass, entry, freezer)
    assert _attributes(hass)["blocked_since"] is not None and _attributes(hass)["blocked_until"] is None
    issue = _issue(hass)
    assert issue is not None and issue.translation_key == "load_switched_off_kept"
    assert issue.translation_placeholders == {"load": "Pool", "since": "2026-12-09 14:00"}

    freezer.move_to("2026-12-11 12:00:00+01:00")
    await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "load_state", POOL) == "blocked"
    assert _state(hass, entry, "load_reason", POOL) == "switched_off"
    assert len(switch_on) == 1 and _issue(hass) is not None


async def test_issue_goes_when_the_load_is_included_again(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, freezer, "2026-12-09 13:59:00+01:00")
    await _block(hass, entry, freezer)
    assert _issue(hass) is not None
    await _manage(hass, False)
    await _manage(hass, True)
    assert _issue(hass) is None
    await _cycle(hass, entry)
    assert _issue(hass) is None
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _attributes(hass)["blocked_since"] is None


async def test_issue_goes_when_the_load_is_on_again(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _start(hass, freezer, "2026-12-09 13:59:00+01:00")
    await _block(hass, entry, freezer)
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry, export=1000)
    assert _issue(hass) is None and _attributes(hass)["blocked_since"] is None


async def test_issue_goes_with_the_entry(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _start(hass, freezer, "2026-12-09 13:59:00+01:00")
    await _block(hass, entry, freezer)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _issue(hass) is None


def _saved_block(hass_storage: dict, saved_at: str, **pool: Any) -> None:
    """Memory of a run that left Pool blocked by an external switch-off."""
    saved = dt_util.parse_datetime(saved_at).timestamp()
    memory = {"managed": True, "commanded": True, "last_seen": False, "switched_off": True, **pool}
    hass_storage[f"{DOMAIN}.{ENTRY_ID}"] = {
        "version": 1, "minor_version": 1, "key": f"{DOMAIN}.{ENTRY_ID}",
        "data": {"saved_at": saved, "active": True, "last_action": None, "loads": {_sid(POOL): memory}},
    }


def _ts(moment: str) -> float:
    return dt_util.parse_datetime(moment).timestamp()


@pytest.mark.parametrize("dated", [True, False])
async def test_restart_after_the_day_change_ends_the_block(
    hass: HomeAssistant, hass_storage: dict, freezer: FrozenDateTimeFactory, dated: bool
) -> None:
    """Also a block saved by a version that did not date it: it counts from the load's last change."""
    since = _ts("2026-12-09 14:00:00+01:00")
    _saved_block(
        hass_storage, "2026-12-09 23:50:00+01:00",
        last_change=since, **({"blocked_since": since} if dated else {}),
    )
    entry = await _start(hass, freezer, "2026-12-10 08:00:00+01:00")
    assert entry.runtime_data.memory[_sid(POOL)].switched_off is False
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _state(hass, entry, "load_state", POOL) not in ("blocked", "manual")
    assert _issue(hass) is None
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=3000)
    assert [c.data["entity_id"] for c in switch_on] == [POOL]


async def test_restart_on_the_same_day_keeps_the_block(
    hass: HomeAssistant, hass_storage: dict, freezer: FrozenDateTimeFactory
) -> None:
    since = _ts("2026-12-09 14:00:00+01:00")
    _saved_block(hass_storage, "2026-12-09 15:00:00+01:00", last_change=since, blocked_since=since)
    entry = await _start(hass, freezer, "2026-12-09 15:05:00+01:00")
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "load_state", POOL) == "blocked"
    assert _state(hass, entry, "load_reason", POOL) == "switched_off"
    assert switch_on == []
    issue = _issue(hass)
    assert issue is not None
    assert issue.translation_placeholders == {
        "load": "Pool", "since": "2026-12-09 14:00", "until": "2026-12-10 00:00",
    }
    assert dt_util.parse_datetime(_attributes(hass)["blocked_since"]).timestamp() == since


async def test_restart_does_not_block_a_load_that_was_not_managed(
    hass: HomeAssistant, hass_storage: dict, freezer: FrozenDateTimeFactory
) -> None:
    """It was on and not managed when Home Assistant stopped, and is off now: not an external switch-off."""
    _saved_block(
        hass_storage, "2026-12-09 15:00:00+01:00", managed=False, commanded=None, last_seen=True,
        switched_off=False, last_change=_ts("2026-12-09 14:00:00+01:00"),
    )
    entry = await _start(hass, freezer, "2026-12-09 15:05:00+01:00")
    await _manage(hass, True)
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_reason", POOL) != "switched_off"
    assert _issue(hass) is None


async def test_no_issue_in_shadow_mode_nor_for_an_unmanaged_load(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, freezer, "2026-12-09 13:59:00+01:00")
    await _block(hass, entry, freezer)
    await _manage(hass, False)
    await _cycle(hass, entry)
    assert _issue(hass) is None
    assert _attributes(hass)["blocked_since"] is None

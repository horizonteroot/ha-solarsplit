"""The requests of the participant on the water heater (docs/coordination-protocol.md).

`grid_allowance`: its plan takes some import from the grid on purpose. SolarSplit does
not take that import for a lack of surplus, hands out nothing with it and leaves room
for it in the heater's limit. `solar_opt_out`: it wants no sun for now. The heater is
saturated at once, its limit goes to its minimum and the surplus goes on, whatever the
conditions of the load say. First the engine alone, then inside Home Assistant.
"""

from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.solarsplit.const import (
    CONF_CONTRACTED_POWER,
    CONF_COOPERATIVE_MODE,
    CONF_GLOBAL_CONDITION,
    CONF_GRID_MARGIN,
    CONF_LIMIT_MAX,
)
from custom_components.solarsplit.engine import (
    Action,
    EngineConfig,
    GridFeed,
    LoadKind,
    LoadState,
    Measurements,
    Reason,
    Regulator,
    decide,
)

from .test_coordination import ALL_DATA, FakeTankWise, _sensor, _tick, _view
from .test_coordinator import (
    HEATER,
    HEATER_POWER,
    HOUSE,
    LIMIT,
    MODE,
    POOL,
    _charger,
    _charger_draws,
    _cycle,
    _heater,
    _limits,
    _load,
    _setup_heater,
)
from .test_participants import FakeParticipant

CFG = EngineConfig(safety_margin=100, on_margin=100, import_tolerance=150, settle_time=30)
NOW = 10_000.0
HEATER_W, PUMP_W = 2500.0, 800.0


def heater(draws: float, limit: float = HEATER_W, **kw: Any) -> LoadState:
    """A water heater behind a diverter, first in line, in its automatic mode."""
    return LoadState(**{
        "id": "heater", "priority": 1, "nominal_w": HEATER_W, "is_on": True, "actual_w": draws,
        "kind": LoadKind.REGULABLE, "accepts": True,
        "regulator": Regulator(auto=True, current=limit, minimum=0, maximum=HEATER_W), **kw,
    })


def pump(**kw: Any) -> LoadState:
    return LoadState(**{"id": "pump", "priority": 2, "nominal_w": PUMP_W, "is_on": True, "owned": True, **kw})


def charger(draws: float, **kw: Any) -> LoadState:
    """A load that regulates itself, ahead of the heater: the heater is limited to what it leaves."""
    return LoadState(**{
        "id": "charger", "priority": 0, "nominal_w": 3700, "is_on": True, "actual_w": draws,
        "kind": LoadKind.VARIABLE, **kw,
    })


def follower(draws: float) -> LoadState:
    """A grid-feed load behind the heater: it follows the grid it is told."""
    return LoadState(
        id="follower", priority=3, nominal_w=3800, is_on=draws > 50, actual_w=draws,
        kind=LoadKind.GRID_FEED, feed=GridFeed(1400, 3800),
    )


# ---------------------------------------------------------------------------
# Grid allowance, in the engine
# ---------------------------------------------------------------------------


def test_import_within_the_allowance_does_not_switch_the_pump_off() -> None:
    # 1800 W of sun: the pump takes 800, the heater the other 1000 and 1500 from the grid.
    meas = Measurements(export_w=0, import_w=1500)
    without = decide(NOW, meas, [heater(2500), pump()], CFG)
    assert without.desired == {"pump": False} and without.action is Action.TURN_OFF
    allowed = decide(NOW, meas, [heater(2500, allowance_w=1500), pump()], CFG)
    assert allowed.desired == {"pump": True} and allowed.action is Action.NONE
    assert allowed.budget == without.budget  # the budget is the sun there is, with or without it


def test_import_beyond_the_allowance_is_still_a_lack_of_surplus() -> None:
    # The same, with 700 W less sun: the allowance covers 1500 of the 2200 imported, and
    # the pump is 700 W short.
    d = decide(NOW, Measurements(0, 2200), [heater(2500, allowance_w=1500), pump()], CFG)
    assert d.desired == {"pump": False} and (d.action, d.load_id) == (Action.TURN_OFF, "pump")


def test_a_pump_the_sun_does_not_cover_goes_off_with_an_allowance_too() -> None:
    # 300 W of sun and the pump on: the heater draws 1000, all of it grid. The allowance
    # covers the heater's import, never the pump's.
    d = decide(NOW, Measurements(0, 1500), [heater(1000, allowance_w=1500), pump()], CFG)
    assert d.desired == {"pump": False}


def test_nothing_is_switched_on_with_the_power_the_allowance_frees() -> None:
    # The heater at full power with 1500 W from the grid: its sun is not handed out.
    d = decide(NOW, Measurements(0, 1500), [heater(2500, allowance_w=1500), pump(is_on=False, owned=False)], CFG)
    assert d.desired == {"pump": False} and d.action is Action.NONE


def test_the_allowance_only_covers_what_the_heater_draws() -> None:
    # The thermostat has cut: the import is somebody else's and counts in full.
    d = decide(NOW, Measurements(0, 900), [heater(0, allowance_w=1500, accepts=False), pump()], CFG)
    assert d.desired == {"pump": False}


def test_the_limit_leaves_room_for_the_allowance() -> None:
    # The charger ahead keeps its 750 W and the heater gets the 650 W left: limited to them.
    loads = [charger(750), heater(650, limit=650)]
    meas = Measurements(export_w=100, import_w=0)
    assert decide(NOW, meas, loads, CFG).limits == {"heater": 650}
    # With 1000 W allowed from the grid the limit is the sun it is given plus them...
    loads = [charger(750), heater(650, limit=650, allowance_w=1000)]
    d = decide(NOW, meas, loads, CFG)
    assert d.limits == {"heater": 1650} and d.writes == {"heater": 1650}
    assert d.reasons["heater"] is Reason.LIMITED
    # ...and never above its maximum.
    d = decide(NOW, meas, [charger(750), heater(650, limit=650, allowance_w=2400)], CFG)
    assert d.limits == {"heater": HEATER_W} and d.reasons["heater"] is Reason.FULL_POWER


def test_the_limit_goes_back_when_the_allowance_ends() -> None:
    # The heater draws 1650 W with the limit raised: 650 of sun and 1000 from the grid.
    meas = Measurements(export_w=0, import_w=900)
    loads = [charger(750), heater(1650, limit=1650)]
    d = decide(NOW, meas, loads, CFG)
    assert d.limits == {"heater": 650} and d.writes == {"heater": 650}


def test_a_heater_that_reached_its_target_still_gets_the_allowance() -> None:
    # Its daily target only says it takes no more sun; the grid heating is its manager's.
    done = heater(0, limit=0, allowance_w=1000, target_done=True, hours_today=3, target_hours=3)
    d = decide(NOW, Measurements(0, 0), [done], CFG)
    assert d.limits == {"heater": 1000} and d.reasons["heater"] is Reason.TARGET_REACHED


def test_a_grid_feed_load_is_not_told_the_import_the_allowance_covers() -> None:
    # Net import 1500 W, all of it the heater's allowance: the follower sees a balanced grid.
    loads = [heater(2500, allowance_w=1500), follower(1600)]
    d = decide(NOW, Measurements(0, 1500), loads, CFG)
    assert d.feeds["follower"].real == 1500 and d.feeds["follower"].allowed == 1500
    assert d.feeds["follower"].virtual == 0
    # What goes over the allowance is told.
    d = decide(NOW, Measurements(0, 2000), loads, CFG)
    assert d.feeds["follower"].virtual == 500
    # Without the allowance it is told all of it, as always.
    d = decide(NOW, Measurements(0, 1500), [heater(2500), follower(1600)], CFG)
    assert d.feeds["follower"].virtual == 1500


def test_allowance_of_a_heater_outside_the_walk_covers_every_load() -> None:
    # The global condition is off and the heater respects it: SolarSplit does not own its
    # power, so its import comes out of everybody's budget unless it is allowed.
    away = heater(1500, allowance_w=1500, global_ok=False, priority=2)
    first = pump(priority=1)
    assert decide(NOW, Measurements(0, 600), [replace_allowance(away, 0), first], CFG).desired == {"pump": False}
    assert decide(NOW, Measurements(0, 600), [away, first], CFG).desired == {"pump": True}


def replace_allowance(load: LoadState, watts: float) -> LoadState:
    return replace(load, allowance_w=watts)


# ---------------------------------------------------------------------------
# Refusal of the sun, in the engine
# ---------------------------------------------------------------------------


def test_opt_out_closes_the_limit_and_the_surplus_goes_on() -> None:
    # 1500 W of sun and a heater that would take them all: nothing is left for the pump.
    off = pump(is_on=False, owned=False)
    d = decide(NOW, Measurements(1500, 0), [heater(0), off], CFG)
    assert d.desired == {"pump": False} and d.limits == {"heater": HEATER_W}
    # It wants no sun: saturated at once, nothing reserved, its limit at its minimum.
    d = decide(NOW, Measurements(1500, 0), [heater(0, opt_out=True), off], CFG)
    assert d.reasons["heater"] is Reason.OPT_OUT and d.saturated == ("heater",)
    assert d.limits == {"heater": 0} and d.writes == {"heater": 0}
    assert d.desired == {"pump": True} and (d.action, d.load_id) == (Action.TURN_ON, "pump")


def test_opt_out_with_nothing_behind_exports() -> None:
    d = decide(NOW, Measurements(1500, 0), [heater(0, opt_out=True)], CFG)
    assert d.limits == {"heater": 0} and d.action is Action.NONE


def test_opt_out_counts_what_the_heater_still_draws() -> None:
    # The limit has not taken effect yet: what it draws is surplus about to be free.
    d = decide(NOW, Measurements(0, 0), [heater(1500, opt_out=True), pump(is_on=False, owned=False)], CFG)
    assert d.budget == 1400 and d.desired == {"pump": False}  # 1400 - 1500 leaves nothing yet


def test_without_opt_out_the_global_condition_gives_the_limit_back() -> None:
    # What SolarSplit has always done with a heater the global condition leaves out: it
    # stops limiting it, so the diverter takes all the sun there is.
    lowered = heater(0, limit=400, global_ok=False)
    lowered = replace_regulator(lowered, lowered=True)
    d = decide(NOW, Measurements(1500, 0), [lowered], CFG)
    assert d.reasons["heater"] is Reason.GLOBAL_CONDITION and d.limits == {} and d.writes == {"heater": HEATER_W}


def replace_regulator(load: LoadState, **changes: Any) -> LoadState:
    return replace(load, regulator=replace(load.regulator, **changes))


def test_opt_out_rules_over_the_global_condition_and_the_other_conditions() -> None:
    off = pump(is_on=False, owned=False, global_ok=True)
    for out in ({"global_ok": False}, {"global_ok": None}, {"eligible": False}, {"in_season": False},
                {"target_done": True}):
        d = decide(NOW, Measurements(1500, 0), [heater(0, opt_out=True, **out), off], CFG)
        assert d.reasons["heater"] is Reason.OPT_OUT, out
        assert d.limits == {"heater": 0} and d.writes == {"heater": 0}, out
        assert d.desired == {"pump": True}, out


def test_opt_out_never_blocks_the_grid_heating() -> None:
    # In manual mode the heater is its manager's (a boost, a planned heating): the limit
    # SolarSplit lowered goes back to its maximum.
    manual = replace_regulator(heater(2500, limit=0, opt_out=True), auto=False, lowered=True)
    d = decide(NOW, Measurements(0, 2500), [manual], CFG)
    assert d.reasons["heater"] is Reason.EXTERNAL and d.limits == {} and d.writes == {"heater": HEATER_W}


def test_opt_out_does_nothing_without_solar_production_or_out_of_its_hands() -> None:
    for out in ({"solar": False}, {"managed": False}, {"available": False}):
        d = decide(NOW, Measurements(0, 0), [heater(0, opt_out=True, **out)], CFG)
        assert d.limits == {} and d.reasons["heater"] is not Reason.OPT_OUT, out


def test_opt_out_is_carried_out_while_the_export_is_limited_or_the_grid_unknown() -> None:
    loads = [heater(0, opt_out=True)]
    for meas, active in ((Measurements(0, 0), False), (None, True)):
        d = decide(NOW, meas, loads, CFG, active=active)
        assert d.writes == {"heater": 0} and d.reasons == {"heater": Reason.OPT_OUT}
    # With the master switch off SolarSplit carries out nothing, and gives the limit back.
    lowered = replace_regulator(loads[0], current=0, lowered=True)
    d = decide(NOW, Measurements(0, 0), [lowered], CFG, active=False, direct=False)
    assert d.writes == {"heater": HEATER_W}


# ---------------------------------------------------------------------------
# Inside Home Assistant: the messages and their answers
# ---------------------------------------------------------------------------

HEATER_DATA = (*ALL_DATA, "request_result", "grid_allowance", "solar_opt_out")
BIG = {CONF_LIMIT_MAX: 2500}


def _until(minutes: float = 15) -> str:
    return (dt_util.utcnow() + timedelta(minutes=minutes)).isoformat()


def _grant(peer: FakeTankWise, watts: float = 1000, minutes: float = 15, request_id: str = "slot") -> None:
    peer.data("grid_allowance", {"action": "grant", "id": request_id, "watts": watts, "until": _until(minutes)})


def _answers(peer: FakeTankWise, request: str = "grid_allowance") -> list[dict[str, Any]]:
    return [m["payload"] for m in peer.sent("request_result") if m["payload"]["request"] == request]


def _answer(peer: FakeTankWise, request: str = "grid_allowance") -> tuple[str, str | None]:
    last = _answers(peer, request)[-1]
    return last["status"], last["reason"]


async def _linked(
    hass: HomeAssistant, power: float = 1600, pool: str = "on", loads: list | None = None, **settings: Any
) -> tuple[FakeTankWise, MockConfigEntry, list]:
    """A cooperative session on the heater (first in line, drawing its 1600 W) with the pump behind it."""
    peer = FakeTankWise(hass, capabilities=HEATER_DATA)
    entry, calls = await _setup_heater(
        hass, power=power, loads=loads or [_heater(1), _load("Pool", POOL, 750, 3)],
        **{CONF_COOPERATIVE_MODE: True, **settings},
    )
    hass.states.async_set(POOL, pool)
    return peer, entry, calls


@pytest.mark.usefixtures("tankwise_domain")
async def test_hello_announces_the_heater_requests(hass: HomeAssistant) -> None:
    peer, _, _ = await _linked(hass)
    capabilities = peer.sent("hello")[0]["payload"]["capabilities"]
    assert {"grid_allowance", "solar_opt_out", "request_result"} <= set(capabilities)


@pytest.mark.usefixtures("tankwise_domain")
async def test_a_grant_is_accepted_and_the_pump_stays_on(hass: HomeAssistant) -> None:
    peer, entry, _ = await _linked(hass)
    switched = async_mock_service(hass, "switch", "turn_off")
    # 1350 W of sun: the pump takes 750, the heater 600 and 1000 from the grid.
    _grant(peer)
    await hass.async_block_till_done()
    (answer,) = _answers(peer)
    assert (answer["status"], answer["id"], answer["watts"], answer["trimmed"]) == ("accepted", "slot", 1000, False)
    assert answer["until"] is not None
    await _cycle(hass, entry, imp=1000)
    assert _view(entry, POOL)[0].reason == "fits" and not switched
    attributes = hass.states.get(_sensor(hass, entry)).attributes
    assert attributes["grid_allowance"]["watts"] == 1000 and attributes["solar_opt_out"] is None

    # Without it the same import is a lack of surplus, and the pump goes off.
    peer.data("grid_allowance", {"action": "release", "id": "slot"})
    await hass.async_block_till_done()
    assert _answer(peer) == ("ended", "released")  # and the cycle it asks for has run
    assert _view(entry, POOL)[0].reason == "no_budget"
    assert [call.data["entity_id"] for call in switched] == [POOL]
    assert hass.states.get(_sensor(hass, entry)).attributes["grid_allowance"] is None


@pytest.mark.usefixtures("tankwise_domain")
async def test_a_grant_raises_the_limit_and_the_end_puts_it_back(hass: HomeAssistant) -> None:
    peer, entry, calls = await _linked(hass, power=650, loads=[_charger(), _heater(2, **BIG)], limit=650)
    _charger_draws(hass, 750)
    await _cycle(hass, entry, export=100)
    assert entry.runtime_data.data.decision.limits == {_view(entry, HEATER)[1]: 650} and not calls

    _grant(peer)
    await _cycle(hass, entry, export=100)
    assert _limits(calls) == [(LIMIT, 1650)]
    hass.states.async_set(LIMIT, "1650", {"min": 0, "max": 3500, "step": 50})
    hass.states.async_set(HEATER_POWER, "1650", {"unit_of_measurement": "W"})

    # The sun it is given is not what it draws: the allocation leaves the grid part out.
    session = entry.runtime_data.coordination.sessions[peer.entry_id]
    session._sent.clear()  # a message that changes goes out once a minute at most: as if it had passed
    await _cycle(hass, entry, imp=900)
    allocation = peer.sent("solar_allocation")[-1]["payload"]
    assert allocation["now_w"] == 750

    peer.data("grid_allowance", {"action": "release", "id": "slot"})
    entry.runtime_data.memory[_view(entry, HEATER)[1]].limit_written = None  # the interval between writes is over
    await _cycle(hass, entry, imp=900)
    assert _limits(calls)[-1] == (LIMIT, 650)


@pytest.mark.usefixtures("tankwise_domain")
async def test_a_grant_expires(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    peer, entry, _ = await _linked(hass)
    _grant(peer, minutes=2)
    await _cycle(hass, entry, imp=1000)
    assert _view(entry, POOL)[0].reason == "fits"
    await _tick(hass, freezer, 60)
    peer.heartbeat()
    await _tick(hass, freezer, 61)
    await _cycle(hass, entry, imp=1000)
    assert _answer(peer) == ("ended", "expired")
    assert entry.runtime_data.allowance is None and _view(entry, POOL)[0].reason == "no_budget"
    # A grant that is already over is not taken.
    _grant(peer, minutes=-1)
    await hass.async_block_till_done()
    assert _answer(peer) == ("rejected", "expired")


@pytest.mark.usefixtures("tankwise_domain")
async def test_a_grant_ends_with_the_session(hass: HomeAssistant) -> None:
    peer, entry, _ = await _linked(hass)
    _grant(peer)
    await _cycle(hass, entry, imp=1000)
    assert entry.runtime_data.allowance is not None
    peer.bye()
    await _cycle(hass, entry, imp=1000)
    assert entry.runtime_data.allowance is None and _view(entry, POOL)[0].reason == "no_budget"


@pytest.mark.usefixtures("tankwise_domain")
async def test_a_new_hello_drops_the_grant_until_it_is_sent_again(hass: HomeAssistant) -> None:
    peer, entry, _ = await _linked(hass)
    _grant(peer)
    await hass.async_block_till_done()
    peer.hello()
    await hass.async_block_till_done()
    assert entry.runtime_data.allowance is None
    _grant(peer)
    await hass.async_block_till_done()
    assert entry.runtime_data.allowance.watts == 1000


@pytest.mark.usefixtures("tankwise_domain")
async def test_cooperative_off_on_one_side_ends_the_grant(hass: HomeAssistant) -> None:
    peer, entry, _ = await _linked(hass)
    _grant(peer)
    await hass.async_block_till_done()
    peer.cooperative = False
    peer.heartbeat()
    await _cycle(hass, entry, imp=1000)
    assert entry.runtime_data.allowance is None
    _grant(peer)  # outside a cooperative session nothing is taken
    await hass.async_block_till_done()
    assert entry.runtime_data.allowance is None and len(_answers(peer)) == 1


@pytest.mark.usefixtures("tankwise_domain")
async def test_the_house_power_limit_trims_or_rejects(hass: HomeAssistant) -> None:
    # 4600 W contracted less a margin of 300: the import may reach 4300 W.
    peer, entry, _ = await _linked(hass, **{CONF_CONTRACTED_POWER: 4600, CONF_GRID_MARGIN: 300})
    await _cycle(hass, entry, imp=0)
    _grant(peer, watts=2000)
    await hass.async_block_till_done()
    assert (_answers(peer)[-1]["watts"], _answers(peer)[-1]["trimmed"]) == (2000, False)

    # The heater draws its 1600 W with the allowance and the rest of the house 2400 more:
    # 4000 W imported, 1600 of them its own. 1900 W are left for it.
    await _cycle(hass, entry, imp=4000)
    _grant(peer, watts=2000)
    await hass.async_block_till_done()
    last = _answers(peer)[-1]
    assert (last["status"], last["watts"], last["trimmed"]) == ("accepted", 1900, True)
    assert entry.runtime_data.allowance.watts == 1900

    # A new one with the house already at its limit is rejected.
    peer.data("grid_allowance", {"action": "release", "id": "slot"})
    hass.states.async_set(HEATER_POWER, "0", {"unit_of_measurement": "W"})
    await _cycle(hass, entry, imp=4290)
    _grant(peer, watts=2000, request_id="next")
    await hass.async_block_till_done()
    assert _answer(peer) == ("rejected", "grid_limit") and entry.runtime_data.allowance is None


@pytest.mark.usefixtures("tankwise_domain")
async def test_one_in_force_ends_when_the_limit_leaves_no_room(hass: HomeAssistant) -> None:
    peer, entry, _ = await _linked(hass, power=0, **{CONF_CONTRACTED_POWER: 4600, CONF_GRID_MARGIN: 300})
    await _cycle(hass, entry, imp=0)
    _grant(peer)
    await _cycle(hass, entry, imp=4290)  # the heater draws nothing: all of it is the house's
    _grant(peer)
    await hass.async_block_till_done()
    assert _answer(peer) == ("ended", "grid_limit") and entry.runtime_data.allowance is None


@pytest.mark.usefixtures("tankwise_domain")
async def test_requests_are_rejected_while_solarsplit_does_not_act(hass: HomeAssistant) -> None:
    peer, entry, _ = await _linked(hass)
    coordinator = entry.runtime_data
    heater_id = _view(entry, HEATER)[1]
    coordinator.set_active(False)
    _grant(peer)
    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await hass.async_block_till_done()
    assert _answer(peer) == ("rejected", "paused") and _answer(peer, "solar_opt_out") == ("rejected", "paused")
    coordinator.set_active(True)
    coordinator.set_managed(heater_id, False)
    _grant(peer)
    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await hass.async_block_till_done()
    assert _answer(peer) == ("rejected", "unmanaged") and _answer(peer, "solar_opt_out") == ("rejected", "unmanaged")
    assert coordinator.allowance is None and coordinator.opt_out is None

    # Accepted, and then SolarSplit stops managing the heater: ended, with the reason.
    coordinator.set_managed(heater_id, True)
    _grant(peer)
    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await hass.async_block_till_done()
    assert _answer(peer) == ("accepted", None) and _answer(peer, "solar_opt_out") == ("accepted", None)
    coordinator.set_managed(heater_id, False)
    await _cycle(hass, entry)
    assert _answer(peer) == ("ended", "unmanaged") and _answer(peer, "solar_opt_out") == ("ended", "unmanaged")


@pytest.mark.usefixtures("tankwise_domain")
async def test_requests_are_rejected_in_shadow_mode(hass: HomeAssistant) -> None:
    peer = FakeTankWise(hass, capabilities=HEATER_DATA)
    await _setup_heater(hass, shadow=True, **{CONF_COOPERATIVE_MODE: True})
    _grant(peer)
    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await hass.async_block_till_done()
    assert _answer(peer) == ("rejected", "shadow") and _answer(peer, "solar_opt_out") == ("rejected", "shadow")


@pytest.mark.usefixtures("tankwise_domain")
async def test_invalid_requests_and_other_participants(hass: HomeAssistant) -> None:
    peer, entry, _ = await _linked(hass)
    for payload in (
        {"action": "grant", "id": "slot", "watts": 0, "until": _until()},
        {"action": "grant", "id": "slot", "watts": "many", "until": _until()},
        {"action": "grant", "id": "slot", "watts": 500},
        {"action": "grant", "watts": 500, "until": _until()},
        {"action": "take", "id": "slot", "watts": 500, "until": _until()},
    ):
        peer.data("grid_allowance", payload)
        await hass.async_block_till_done()
        assert _answer(peer) == ("rejected", "invalid"), payload
    peer.data("solar_opt_out", {"active": "yes"})
    await hass.async_block_till_done()
    assert _answer(peer, "solar_opt_out") == ("rejected", "invalid")
    assert entry.runtime_data.allowance is None and entry.runtime_data.opt_out is None

    # A participant that does not look after the water heater cannot ask for either.
    other = FakeParticipant(hass, capabilities=("request_result",))
    other.hello()
    await hass.async_block_till_done()
    other.send("grid_allowance", action="grant", id="x", watts=500, until=_until())
    other.send("solar_opt_out", active=True)
    await hass.async_block_till_done()
    results = other.sent("request_result")
    assert [(r["request"], r["status"], r["reason"]) for r in results] == [
        ("grid_allowance", "rejected", "not_supported"), ("solar_opt_out", "rejected", "not_supported"),
    ]


@pytest.mark.usefixtures("tankwise_domain")
async def test_opt_out_closes_the_limit_and_the_pump_takes_the_sun(hass: HomeAssistant) -> None:
    peer, entry, calls = await _linked(hass, power=0, pool="off")
    switched = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=1500)
    assert not calls and not switched  # the heater could take it all: the pump waits

    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await hass.async_block_till_done()
    assert _answer(peer, "solar_opt_out") == ("accepted", None)
    await _cycle(hass, entry, export=1500)
    view, _ = _view(entry, HEATER)
    assert view.reason == "opt_out" and view.saturated
    assert _limits(calls) == [(LIMIT, 0)]
    assert [call.data["entity_id"] for call in switched] == [POOL]
    assert hass.states.get(_sensor(hass, entry)).attributes["solar_opt_out"] == {"reason": "away", "until": None}

    # Withdrawn: the limit goes back to its maximum and the heater has its place again.
    hass.states.async_set(LIMIT, "0", {"min": 0, "max": 3500, "step": 50})
    entry.runtime_data.memory[_view(entry, HEATER)[1]].limit_written = None
    peer.data("solar_opt_out", {"active": False, "reason": "away", "until": None})
    await hass.async_block_till_done()
    assert _answer(peer, "solar_opt_out") == ("ended", "released")
    await _cycle(hass, entry, export=1500)
    assert _limits(calls)[-1] == (LIMIT, 1600) and _view(entry, HEATER)[0].reason == "full_power"


@pytest.mark.usefixtures("tankwise_domain")
async def test_opt_out_rules_with_the_global_condition_off(hass: HomeAssistant) -> None:
    hass.states.async_set(HOUSE, "off")
    peer, entry, calls = await _linked(hass, power=0, pool="off", **{CONF_GLOBAL_CONDITION: HOUSE})
    await _cycle(hass, entry, export=1500)
    # The home is away: SolarSplit leaves the heater as it is, with its limit at the maximum.
    assert _view(entry, HEATER)[0].reason == "global_condition" and not calls

    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await _cycle(hass, entry, export=1500)
    assert _view(entry, HEATER)[0].reason == "opt_out" and _limits(calls) == [(LIMIT, 0)]


@pytest.mark.usefixtures("tankwise_domain")
async def test_opt_out_ends_with_the_session_and_expires(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    peer, entry, calls = await _linked(hass, power=0, pool="off")
    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": _until(2)})
    await _cycle(hass, entry, export=1500)
    assert _limits(calls) == [(LIMIT, 0)]
    hass.states.async_set(LIMIT, "0", {"min": 0, "max": 3500, "step": 50})
    await _tick(hass, freezer, 60)
    peer.heartbeat()
    await _tick(hass, freezer, 61)
    await _cycle(hass, entry, export=1500)
    assert _answer(peer, "solar_opt_out") == ("ended", "expired")
    assert _limits(calls)[-1] == (LIMIT, 1600)

    hass.states.async_set(LIMIT, "1600", {"min": 0, "max": 3500, "step": 50})
    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await _tick(hass, freezer, 60)
    await _cycle(hass, entry, export=1500)
    assert _limits(calls)[-1] == (LIMIT, 0)
    hass.states.async_set(LIMIT, "0", {"min": 0, "max": 3500, "step": 50})
    peer.bye()
    await _tick(hass, freezer, 60)
    await _cycle(hass, entry, export=1500)
    assert entry.runtime_data.opt_out is None and _limits(calls)[-1] == (LIMIT, 1600)


@pytest.mark.usefixtures("tankwise_domain")
async def test_opt_out_gives_way_to_what_the_heater_takes_from_the_grid(hass: HomeAssistant) -> None:
    peer, entry, calls = await _linked(hass, power=0, pool="off")
    peer.data("solar_opt_out", {"active": True, "reason": "away", "until": None})
    await _cycle(hass, entry, export=1500)
    assert _limits(calls) == [(LIMIT, 0)]
    # The mocked service does not move the entity: the limit as the device would show it.
    hass.states.async_set(LIMIT, "0", {"min": 0, "max": 3500, "step": 50})
    memory = entry.runtime_data.memory[_view(entry, HEATER)[1]]
    memory.lowered = True

    # A boost puts the regulator in manual mode: the limit goes back at once.
    hass.states.async_set(MODE, "Manual", {"options": ["Apagado", "Auto", "Manual"]})
    await _cycle(hass, entry, imp=1600)
    assert _limits(calls)[-1] == (LIMIT, 1600) and _view(entry, HEATER)[0].reason == "external"

    # A grid allowance in automatic mode does too, even if the refusal was not withdrawn.
    hass.states.async_set(MODE, "Auto", {"options": ["Apagado", "Auto", "Manual"]})
    hass.states.async_set(LIMIT, "0", {"min": 0, "max": 3500, "step": 50})
    memory.limit_written, memory.lowered = None, True
    _grant(peer)
    await _cycle(hass, entry, imp=1000)
    assert _limits(calls)[-1] == (LIMIT, 1600) and _view(entry, HEATER)[0].reason == "full_power"


@pytest.mark.usefixtures("tankwise_domain")
async def test_an_older_participant_changes_nothing(hass: HomeAssistant) -> None:
    """A TankWise that announces neither message never sends them: everything as before."""
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, calls = await _setup_heater(
        hass, power=0, loads=[_heater(1), _load("Pool", POOL, 750, 3)], **{CONF_COOPERATIVE_MODE: True},
    )
    await _cycle(hass, entry, export=1500)
    coordinator = entry.runtime_data
    assert coordinator.allowance is None and coordinator.opt_out is None and not calls
    assert not peer.sent("request_result") and _view(entry, HEATER)[0].reason == "full_power"

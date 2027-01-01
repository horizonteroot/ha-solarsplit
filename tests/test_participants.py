"""The protocol as a standard (docs/coordination-protocol.md): any integration can be a participant.

A made-up integration of another domain, with the switched profile, coordinates the
pool pump: its need replaces the objective entities, its requests switch the pump,
and the arbitration with the water heater's participant decides when they meet. The
participants only talk through the `energy_coordination` events.
"""

from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant, ServiceCall, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.solarsplit.const import (
    CONF_CONTRACTED_POWER,
    CONF_COOPERATIVE_MODE,
    CONF_COOPERATIVE_ORDER,
    CONF_GRID_MARGIN,
    CONF_HOLD_MAX,
    CONF_MIN_ENTITY,
    CONF_MIN_ON,
    CONF_OFF_DELAY,
    CONF_SOLAR_ENTITY,
    CONF_TARGET_ENTITY,
    CONF_URGENCY_PRIORITY,
    DOMAIN,
    ORDER_REGULABLE_FIRST,
)
from custom_components.solarsplit.coordination import EVENT_COORDINATION

from .test_coordination import FakeTankWise
from .test_coordinator import (
    HEATER_POWER,
    POOL,
    _cycle,
    _entity,
    _heater,
    _load,
    _setup_heater,
    _sid,
    _state,
)
from .test_maintenance import UPTIME, _device_with_uptime

SPA = "spakeeper"  # a domain SolarSplit has never heard of
SPA_ID = "01KPEERSPAKEEPER0000000000"
PUMP = _sid(POOL)
MINIMUM = "sensor.pump_minimum_hours"
MAXIMUM = "sensor.pump_maximum_hours"
SUN = "binary_sensor.solar_production"


class FakeParticipant:
    """A participant of another domain with the switched profile, driven by the test."""

    def __init__(
        self, hass: HomeAssistant, *, domain: str = SPA, entry_id: str = SPA_ID, cooperative: bool = True,
        entities: tuple[str, ...] = (POOL,), profile: str | None = "switched",
        capabilities: tuple[str, ...] = (
            "load_need", "urgency", "run_request", "hold", "safety_stop", "request_result", "load_state",
            "load_plan", "stop_notice", "solar_state", "power_margin",
        ),
    ) -> None:
        self.hass, self.domain, self.entry_id = hass, domain, entry_id
        self.cooperative, self.entities, self.profile, self.capabilities = cooperative, entities, profile, capabilities
        self.received: list[dict[str, Any]] = []
        self.entry = MockConfigEntry(domain=domain, entry_id=entry_id, state=ConfigEntryState.LOADED)
        self.entry.add_to_hass(hass)
        self._seq = 0
        hass.bus.async_listen(EVENT_COORDINATION, self._on_event)

    @callback
    def _on_event(self, event: Event) -> None:
        if event.data.get("sender") != DOMAIN or event.data.get("to") not in (None, self.entry_id):
            return
        self.received.append(dict(event.data))
        if event.data["type"] == "hello" and not event.data["payload"]["reply"]:
            self.hello(reply=True, to=event.data["entry_id"])

    def _fire(self, kind: str, payload: dict[str, Any], to: str | None = None) -> None:
        self.hass.bus.async_fire(EVENT_COORDINATION, {
            "protocol": 1, "type": kind, "sender": self.domain, "entry_id": self.entry_id,
            "to": to, "sent_at": dt_util.utcnow().isoformat(), "payload": payload,
        })

    def hello(self, reply: bool = False, to: str | None = None) -> None:
        payload = {
            "versions": [1], "capabilities": list(self.capabilities), "cooperative": self.cooperative,
            "regulator_entities": list(self.entities), "reply": reply,
        }
        if self.profile is not None:
            payload["profile"] = self.profile
        self._fire("hello", payload, to)

    def heartbeat(self) -> None:
        self._seq += 1
        self._fire("heartbeat", {"seq": self._seq, "cooperative": self.cooperative, "maintenance": False})

    def send(self, message: str, /, **payload: Any) -> None:
        self._fire(message, payload)

    def sent(self, kind: str) -> list[dict[str, Any]]:
        return [message["payload"] for message in self.received if message["type"] == kind]

    def results(self, request: str | None = None) -> list[tuple[str, str | None]]:
        """(status, reason) of every answer, in order."""
        return [
            (payload["status"], payload["reason"]) for payload in self.sent("request_result")
            if request is None or payload["request"] == request
        ]


def _switches(hass: HomeAssistant) -> list[tuple[str, str]]:
    """Real switch services: they change the state, and every call is kept as (service, entity)."""
    calls: list[tuple[str, str]] = []

    def register(service: str, state: str) -> None:
        async def handle(call: ServiceCall) -> None:
            for entity_id in [call.data["entity_id"]] if isinstance(call.data["entity_id"], str) else call.data["entity_id"]:
                calls.append((service, entity_id))
                hass.states.async_set(entity_id, state)

        hass.services.async_register("switch", service, handle)

    register("turn_on", "on")
    register("turn_off", "off")
    return calls


async def _linked(
    hass: HomeAssistant, *, shadow: bool = False, cooperative: bool = True, pump: dict[str, Any] | None = None,
    **settings: Any,
) -> tuple[MockConfigEntry, FakeParticipant, list[tuple[str, str]]]:
    """SolarSplit with the pump and the heater, and the participant of the pump greeting it."""
    entry, _ = await _setup_heater(
        hass, shadow=shadow, power=0, loads=[_load("Pool", POOL, 530, 1, **(pump or {})), _heater(2)],
        **{CONF_COOPERATIVE_MODE: True, **settings},
    )
    calls = _switches(hass)
    spa = FakeParticipant(hass, cooperative=cooperative)
    spa.hello()
    await hass.async_block_till_done()
    await _cycle(hass, entry)
    return entry, spa, calls


async def _advance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MockConfigEntry, seconds: float,
    export: float = 0, imp: float = 0, spa: FakeParticipant | None = None,
) -> None:
    """Let time pass (heartbeats included, so the session lives) and run a cycle."""
    left = seconds
    while left > 0:
        step = min(left, 60)
        freezer.tick(timedelta(seconds=step))
        if spa is not None:
            spa.heartbeat()
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        left -= step
    await _cycle(hass, entry, export=export, imp=imp)


def _session(entry: MockConfigEntry, entry_id: str = SPA_ID):
    return entry.runtime_data.coordination.sessions.get(entry_id)


def _memory(entry: MockConfigEntry):
    return entry.runtime_data.memory[PUMP]


# ----------------------------------------------------------------------
# The session: any domain, one session per pair
# ----------------------------------------------------------------------


async def test_a_participant_of_another_domain_links_by_itself(hass: HomeAssistant) -> None:
    """A domain SolarSplit never heard of greets it, matches the pump and goes cooperative."""
    entry, spa, _ = await _linked(hass)
    (hello,) = spa.sent("hello")
    assert hello["reply"] is True and POOL in hello["regulator_entities"]
    session = _session(entry)
    assert session.state == "cooperative" and session.domain == SPA
    assert entry.runtime_data.switched[PUMP] is session
    state = hass.states.get(_entity(hass, f"{entry.entry_id}_coordination"))
    assert state.state == "cooperative"
    (participant,) = state.attributes["participants"]
    assert participant["peer"] == {"domain": SPA, "entry_id": SPA_ID}
    assert participant["profile"] == "switched" and participant["state"] == "cooperative"
    # It is told who has the pump.
    assert spa.sent("load_state")[-1] == {"managed": True, "reason": None, "on": False, "cause": "no_budget"}


async def test_the_domain_is_remembered_and_greeted_after_a_reload(hass: HomeAssistant) -> None:
    """Once it has had a session, SolarSplit greets that domain on its own setup, like TankWise."""
    entry, spa, _ = await _linked(hass)
    spa.received.clear()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [message["type"] for message in spa.received][:2] == ["bye", "hello"]
    assert spa.received[1]["to"] is None and spa.received[1]["payload"]["reply"] is False
    assert _session(entry).state == "cooperative"


async def test_without_a_profile_it_is_the_kind_of_the_load_it_matches(hass: HomeAssistant) -> None:
    entry, _ = await _setup_heater(hass, power=0, **{CONF_COOPERATIVE_MODE: True})
    spa = FakeParticipant(hass, profile=None)
    spa.hello()
    await hass.async_block_till_done()
    await _cycle(hass, entry)
    assert _session(entry).state == "cooperative"
    assert PUMP in entry.runtime_data.switched


async def test_a_device_it_does_not_manage_stays_independent(hass: HomeAssistant) -> None:
    entry, _ = await _setup_heater(hass, power=0, **{CONF_COOPERATIVE_MODE: True})
    spa = FakeParticipant(hass, entities=("switch.other_pump",))
    spa.hello()
    await hass.async_block_till_done()
    assert _session(entry).state == "independent"
    spa.send("run_request", id="a", action="start", duration_s=600, reason="boost")
    await hass.async_block_till_done()
    assert spa.sent("request_result") == []


@pytest.mark.usefixtures("tankwise_domain")
async def test_sessions_do_not_affect_each_other(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """TankWise cooperative; the other participant proposed, then cooperative, then degraded and back."""
    tank = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, power=0, **{CONF_COOPERATIVE_MODE: True})
    spa = FakeParticipant(hass, cooperative=False)
    spa.hello()
    await hass.async_block_till_done()
    sessions = entry.runtime_data.coordination.sessions
    assert {s.domain: s.state for s in sessions.values()} == {tank.domain: "cooperative", SPA: "proposed"}
    # The sensor shows the session that most needs attention; each one is listed.
    state = hass.states.get(_entity(hass, f"{entry.entry_id}_coordination"))
    assert state.state == "proposed" and state.attributes["peer"]["domain"] == SPA
    assert {p["peer"]["domain"]: p["state"] for p in state.attributes["participants"]} == {
        tank.domain: "cooperative", SPA: "proposed",
    }

    spa.cooperative = True
    spa.heartbeat()
    await hass.async_block_till_done()
    assert {s.domain: s.state for s in sessions.values()} == {tank.domain: "cooperative", SPA: "cooperative"}

    # Only TankWise keeps its heartbeat: the other session degrades alone.
    for _ in range(6):
        freezer.tick(timedelta(seconds=60))
        tank.heartbeat()
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert {s.domain: s.state for s in sessions.values()} == {tank.domain: "cooperative", SPA: "degraded"}
    # Its heartbeat comes back: SolarSplit asks for a new hello, and its reply restores the session.
    spa.heartbeat()
    await hass.async_block_till_done()
    assert {s.domain: s.state for s in sessions.values()} == {tank.domain: "cooperative", SPA: "cooperative"}


@pytest.mark.usefixtures("tankwise_domain")
async def test_no_common_version_raises_an_issue_for_that_participant_only(hass: HomeAssistant) -> None:
    FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, power=0, **{CONF_COOPERATIVE_MODE: True})
    spa = FakeParticipant(hass)
    spa._fire("hello", {
        "versions": [7], "capabilities": [], "cooperative": True, "regulator_entities": [POOL],
        "profile": "switched", "reply": False,
    })
    await hass.async_block_till_done()
    sessions = entry.runtime_data.coordination.sessions
    assert {s.domain: s.state for s in sessions.values()} == {FakeTankWise.domain: "cooperative", SPA: "independent"}
    issues = [issue_id for (domain, issue_id) in ir.async_get(hass).issues if domain == DOMAIN]
    assert issues == [f"coordination_incompatible_{entry.entry_id}_{SPA_ID}"]


async def test_unknown_types_and_fields_are_ignored(hass: HomeAssistant) -> None:
    entry, spa, _ = await _linked(hass)
    spa.send("teleport", where="moon")
    spa.send("load_need", guaranteed_h=2, done_h=0.5, maximum_h=None, deadline=None, colour="blue")
    await hass.async_block_till_done()
    await _cycle(hass, entry)
    assert _session(entry).state == "cooperative"
    assert entry.runtime_data.objectives[PUMP].minimum == 2


# ----------------------------------------------------------------------
# load_need and urgency
# ----------------------------------------------------------------------


async def test_load_need_replaces_the_objective_entities(hass: HomeAssistant) -> None:
    """In a cooperative session the need rules; when the session ends, the entities again."""
    hass.states.async_set(MINIMUM, "5")
    hass.states.async_set(MAXIMUM, "9")
    entry, spa, _ = await _linked(hass, pump={CONF_MIN_ENTITY: MINIMUM, CONF_TARGET_ENTITY: MAXIMUM})
    objective = entry.runtime_data.objectives[PUMP]
    assert (objective.minimum, objective.maximum, objective.external) == (5, 9, False)

    deadline = (dt_util.now() + timedelta(hours=3)).replace(microsecond=0)
    spa.send("load_need", guaranteed_h=2.0, maximum_h=4.0, deadline=deadline.isoformat(), done_h=0.5,
             policy="cheapest")
    await hass.async_block_till_done()
    await _cycle(hass, entry)
    objective = entry.runtime_data.objectives[PUMP]
    assert (objective.minimum, objective.maximum, objective.done) == (2.0, 4.0, 0.5)
    assert objective.deadline == deadline.timestamp() and objective.external
    assert objective.pending == 1.5

    spa.cooperative = False
    spa.heartbeat()
    await hass.async_block_till_done()
    await _cycle(hass, entry)
    objective = entry.runtime_data.objectives[PUMP]
    assert (objective.minimum, objective.maximum, objective.external) == (5, 9, False)


async def test_urgency_of_another_kind_uses_the_urgency_priority(hass: HomeAssistant) -> None:
    entry, spa, _ = await _linked(hass, pump={CONF_URGENCY_PRIORITY: 1})
    coordinator = entry.runtime_data
    coordinator.set_priority(PUMP, 5)
    await _cycle(hass, entry)
    assert coordinator.data.loads[PUMP].effective_priority == 5
    spa.send("urgency", level="critical", reason="chlorine", until=None, kind="water_quality")
    await hass.async_block_till_done()
    await _cycle(hass, entry)
    assert coordinator.data.loads[PUMP].effective_priority == 1
    spa.send("urgency", level="none", reason=None, until=None, kind="water_quality")
    await hass.async_block_till_done()
    await _cycle(hass, entry)
    assert coordinator.data.loads[PUMP].effective_priority == 5


async def test_grid_allowed_runs_an_urgent_minimum_from_the_grid_now(hass: HomeAssistant) -> None:
    """With the policy `cheapest` the hours missing wait for their planned hour; with `grid_allowed`, not."""
    entry, spa, calls = await _linked(hass)
    deadline = (dt_util.now() + timedelta(hours=6)).isoformat()
    spa.send("urgency", level="critical", reason="orp_low", until=None, kind="water_quality")
    spa.send("load_need", guaranteed_h=1.0, maximum_h=None, deadline=deadline, done_h=0.0, policy="cheapest")
    await hass.async_block_till_done()
    await _cycle(hass, entry, imp=300)
    assert calls == [] and _state(hass, entry, "load_reason", POOL) != "grid_fill_urgent"

    spa.send("load_need", guaranteed_h=1.0, maximum_h=None, deadline=deadline, done_h=0.0, policy="grid_allowed")
    await hass.async_block_till_done()
    await _cycle(hass, entry, imp=300)
    assert calls == [("turn_on", POOL)]
    await _cycle(hass, entry, imp=830)
    assert _state(hass, entry, "load_reason", POOL) == "grid_fill_urgent"


# ----------------------------------------------------------------------
# run_request
# ----------------------------------------------------------------------


async def test_run_request_of_30_minutes_without_sun(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """On at once with no surplus, the time counts, off when it ends; no Manage, no external-off block."""
    entry, spa, calls = await _linked(hass)
    spa.send("run_request", id="boost", action="start", duration_s=1800, reason="boost")
    await hass.async_block_till_done()
    (accepted,) = spa.sent("request_result")
    assert (accepted["request"], accepted["id"], accepted["status"]) == ("run_request", "boost", "accepted")
    assert dt_util.parse_datetime(accepted["until"]) == (dt_util.utcnow() + timedelta(seconds=1800)).replace(microsecond=0)
    assert calls == [("turn_on", POOL)]

    await _advance(hass, freezer, entry, 900, imp=830, spa=spa)
    assert _state(hass, entry, "load_state", POOL) == "on"
    assert _state(hass, entry, "load_reason", POOL) == "run_request"
    assert calls == [("turn_on", POOL)]

    await _advance(hass, freezer, entry, 960, imp=830, spa=spa)
    await _cycle(hass, entry, imp=830)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert spa.results("run_request") == [("accepted", None), ("ended", "completed")]
    await _cycle(hass, entry, imp=300)
    memory = _memory(entry)
    assert memory.managed is True and memory.switched_off is False
    assert _state(hass, entry, "load_state", POOL) == "off"
    assert 0.5 <= entry.runtime_data.data.loads[PUMP].on_today <= 0.53
    # Without the request it starts with surplus as always: nothing was left blocked.
    await _advance(hass, freezer, entry, 60, export=2000, spa=spa)
    assert calls[-1] == ("turn_on", POOL)


async def _night(
    hass: HomeAssistant, **pump: Any
) -> tuple[MockConfigEntry, FakeParticipant, list[tuple[str, str]]]:
    """No solar production, and the pump with the times of a real one: 15 min on at least, 2 min of off delay."""
    hass.states.async_set(SUN, "off")
    entry, spa, calls = await _linked(
        hass, pump={CONF_MIN_ON: 15, CONF_OFF_DELAY: 120, **pump}, **{CONF_SOLAR_ENTITY: SUN},
    )
    assert _state(hass, entry, "mode") == "no_solar"
    return entry, spa, calls


def _last(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[str, str, str]:
    attributes = hass.states.get(_entity(hass, f"{entry.entry_id}_last_decision")).attributes
    return attributes["last_action"], attributes["last_load"], attributes["last_reason"]


async def test_a_run_request_at_night_runs_until_it_ends_whatever_the_budget(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A real night: the house importing 1.2 kW, the pump asked to run. It was switched off for
    `no_budget` two minutes after the request ended; now nothing but the end of the request stops it."""
    entry, spa, calls = await _night(hass)
    spa.send("run_request", id="boost", action="start", duration_s=2400, reason="boost")
    await hass.async_block_till_done()
    assert calls == [("turn_on", POOL)] and _last(hass, entry) == ("turn_on", "Pool", "run_request")

    for minute in range(1, 40):  # every minute for 39 minutes, well past the 27 of that night
        await _advance(hass, freezer, entry, 60, imp=1690, spa=spa)
        assert calls == [("turn_on", POOL)], minute
        assert _state(hass, entry, "mode") == "no_solar"
        assert float(_state(hass, entry, "budget")) < -1000
        assert _state(hass, entry, "load_reason", POOL) == "run_request"
    assert _memory(entry).requested is True

    await _advance(hass, freezer, entry, 65, imp=1690, spa=spa)  # the 40 minutes are over
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert _last(hass, entry) == ("turn_off", "Pool", "request_end")
    assert spa.results("run_request") == [("accepted", None), ("ended", "completed")]
    # One notice, for the end of the request: never one for a surplus that was never there.
    assert [notice["reason"] for notice in spa.sent("stop_notice")] == ["request_end"]
    await _advance(hass, freezer, entry, 60, imp=1230, spa=spa)
    memory = _memory(entry)
    assert memory.requested is False and memory.switched_off is False and memory.managed is True
    assert _state(hass, entry, "load_reason", POOL) == "no_solar"
    assert spa.sent("load_state")[-1]["on"] is False and spa.sent("load_state")[-1]["managed"] is True


async def test_a_reading_run_at_night_ends_when_it_ends_not_two_minutes_later(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """25 minutes asked: off at 25, for `request_end`, without the off delay of a load that lost its surplus."""
    entry, spa, calls = await _night(hass)
    spa.send("run_request", id="reading", action="start", duration_s=1500, reason="reading")
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 1495, imp=1690, spa=spa)
    assert calls == [("turn_on", POOL)] and _state(hass, entry, "load_reason", POOL) == "run_request"
    await _advance(hass, freezer, entry, 10, imp=1690, spa=spa)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert _last(hass, entry) == ("turn_off", "Pool", "request_end")


async def test_withdrawing_a_run_request_at_night_switches_the_pump_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Cancelled: off for that reason once the minimum on time allows it. Not managed: left as it is."""
    entry, spa, calls = await _night(hass)
    spa.send("run_request", id="boost", action="start", duration_s=7200, reason="boost")
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 600, imp=1690, spa=spa)
    spa.send("run_request", id="boost", action="cancel")
    await hass.async_block_till_done()
    await _cycle(hass, entry, imp=1690)
    assert calls == [("turn_on", POOL)] and _state(hass, entry, "load_reason", POOL) == "min_on_time"
    await _advance(hass, freezer, entry, 305, imp=1690, spa=spa)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert _last(hass, entry) == ("turn_off", "Pool", "request_end")
    assert spa.results() == [("accepted", None), ("ended", "cancelled")]

    # Again, and this time the user takes the pump out of SolarSplit's hands meanwhile.
    await _advance(hass, freezer, entry, 600, imp=1230, spa=spa)
    spa.send("run_request", id="boost", action="start", duration_s=1200, reason="boost")
    await hass.async_block_till_done()
    assert calls[-1] == ("turn_on", POOL)
    await _advance(hass, freezer, entry, 600, imp=1690, spa=spa)
    entry.runtime_data.set_managed(PUMP, False)
    await _advance(hass, freezer, entry, 1200, imp=1690, spa=spa)
    assert calls[-1] == ("turn_on", POOL) and hass.states.get(POOL).state == "on"
    assert _state(hass, entry, "load_reason", POOL) == "unmanaged"


async def test_maintenance_holds_the_requests_of_a_participant_too(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The pump's device restarts at night (a real case): nothing is switched until its margin ends,
    neither the end of a run request nor the start of a new one."""
    _device_with_uptime(hass, "2026-12-20T20:12:36+00:00")
    entry, spa, calls = await _night(hass)
    spa.send("run_request", id="reading", action="start", duration_s=1500, reason="reading")
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 1440, imp=1690, spa=spa)
    assert calls == [("turn_on", POOL)]

    hass.states.async_set(UPTIME, dt_util.utcnow().isoformat())  # it restarts a minute before the end
    await _advance(hass, freezer, entry, 120, imp=1690, spa=spa)
    decision = hass.states.get(_entity(hass, f"{entry.entry_id}_last_decision"))
    assert (decision.state, decision.attributes["reason"]) == ("none", "maintenance")
    assert decision.attributes["maintenance"] == "restart"
    assert calls == [("turn_on", POOL)] and _state(hass, entry, "load_reason", POOL) == "maintenance"
    for _ in range(8):
        await _advance(hass, freezer, entry, 60, imp=1690, spa=spa)
        assert calls == [("turn_on", POOL)]
        assert hass.states.get(_entity(hass, f"{entry.entry_id}_last_decision")).state == "none"
    await _advance(hass, freezer, entry, 65, imp=1690, spa=spa)  # ten minutes after the restart
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert _last(hass, entry) == ("turn_off", "Pool", "request_end")

    # A new request inside another window: accepted, and switched on only once the window ends.
    await _advance(hass, freezer, entry, 900, imp=1230, spa=spa)
    hass.states.async_set(UPTIME, dt_util.utcnow().isoformat())
    await _cycle(hass, entry, imp=1230)
    spa.send("run_request", id="boost", action="start", duration_s=3600, reason="boost")
    await hass.async_block_till_done()
    assert spa.results("run_request")[-1] == ("accepted", None)
    await _advance(hass, freezer, entry, 540, imp=1230, spa=spa)
    assert calls[-1] == ("turn_off", POOL)
    assert _state(hass, entry, "load_reason", POOL) == "maintenance"
    await _advance(hass, freezer, entry, 65, imp=1230, spa=spa)
    assert calls[-1] == ("turn_on", POOL) and _last(hass, entry) == ("turn_on", "Pool", "run_request")


async def test_cancelling_a_run_request_switches_the_pump_off(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, spa, calls = await _linked(hass)
    spa.send("run_request", id="boost", action="start", duration_s=3600, reason="boost")
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 300, imp=830, spa=spa)
    spa.send("run_request", id="boost", action="cancel")
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 60, imp=830, spa=spa)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert spa.results() == [("accepted", None), ("ended", "cancelled")]
    assert _memory(entry).switched_off is False


async def test_a_run_request_respects_the_minimum_on_time(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, spa, calls = await _linked(hass, pump={CONF_MIN_ON: 10})
    spa.send("run_request", id="reading", action="start", duration_s=120, reason="reading")
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 300, imp=830, spa=spa)
    assert calls == [("turn_on", POOL)]
    assert _state(hass, entry, "load_reason", POOL) == "min_on_time"
    await _advance(hass, freezer, entry, 360, imp=830, spa=spa)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]


async def test_requests_are_rejected_while_solarsplit_does_not_switch(hass: HomeAssistant) -> None:
    """Shadow mode, Manage off and the master switch off: rejected with the reason, and said in load_state."""
    entry, spa, calls = await _linked(hass, shadow=True)
    assert spa.sent("load_state")[-1]["managed"] is False and spa.sent("load_state")[-1]["reason"] == "shadow"
    spa.send("run_request", id="a", action="start", duration_s=600, reason="boost")
    spa.send("hold", id="h", action="start", until=(dt_util.utcnow() + timedelta(minutes=5)).isoformat())
    spa.send("safety_stop", action="stop", reason="dry_run")
    await hass.async_block_till_done()
    assert spa.results() == [("rejected", "shadow")] * 3
    assert calls == [] and _memory(entry).stopped is None


async def test_requests_are_rejected_with_manage_off_or_paused(hass: HomeAssistant) -> None:
    entry, spa, calls = await _linked(hass)
    coordinator = entry.runtime_data
    coordinator.set_managed(PUMP, False)
    spa.send("run_request", id="a", action="start", duration_s=600, reason="boost")
    await hass.async_block_till_done()
    coordinator.set_managed(PUMP, True)
    coordinator.set_active(False)
    spa.send("run_request", id="a", action="start", duration_s=600, reason="boost")
    await hass.async_block_till_done()
    assert spa.results() == [("rejected", "unmanaged"), ("rejected", "paused")]
    assert calls == []


async def test_a_run_request_over_the_power_limit_is_rejected(hass: HomeAssistant) -> None:
    entry, spa, calls = await _linked(hass, **{CONF_CONTRACTED_POWER: 3450, CONF_GRID_MARGIN: 300})
    await _cycle(hass, entry, imp=2900)
    spa.send("run_request", id="a", action="start", duration_s=600, reason="frost")
    await hass.async_block_till_done()
    assert spa.results() == [("rejected", "grid_limit")]
    await _cycle(hass, entry, imp=1000)
    spa.send("run_request", id="a", action="start", duration_s=600, reason="frost")
    await hass.async_block_till_done()
    assert spa.results()[-1] == ("accepted", None) and calls == [("turn_on", POOL)]


async def test_invalid_requests_are_answered(hass: HomeAssistant) -> None:
    _entry, spa, _ = await _linked(hass)
    spa.send("run_request", id="a", action="start", duration_s=-5, reason="boost")
    spa.send("run_request", action="start", duration_s=60, reason="boost")
    spa.send("hold", id="h", action="start", until="yesterday")
    await hass.async_block_till_done()
    assert spa.results() == [("rejected", "invalid")] * 3


# ----------------------------------------------------------------------
# hold and stop_notice
# ----------------------------------------------------------------------


async def test_a_hold_keeps_the_pump_on_past_the_end_of_its_surplus(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """On by surplus; the surplus goes; the hold keeps it on until it expires, then the plan rules again."""
    entry, spa, calls = await _linked(hass)
    await _advance(hass, freezer, entry, 60, export=2000, spa=spa)
    assert calls == [("turn_on", POOL)]
    until = dt_util.utcnow() + timedelta(minutes=20)
    spa.send("hold", id="dose", action="start", until=until.isoformat(), reason="dose")
    await hass.async_block_till_done()
    (accepted,) = spa.sent("request_result")
    assert accepted["status"] == "accepted" and accepted["trimmed"] is False

    await _advance(hass, freezer, entry, 600, imp=830, spa=spa)
    assert calls == [("turn_on", POOL)]
    assert _state(hass, entry, "load_reason", POOL) == "hold"
    assert hass.states.get(_entity(hass, f"{PUMP}_load_state")).attributes["hold_until"] is not None
    await _advance(hass, freezer, entry, 660, imp=830, spa=spa)
    await _cycle(hass, entry, imp=830)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert spa.results("hold") == [("accepted", None), ("ended", "expired")]
    assert _memory(entry).switched_off is False


async def test_a_hold_is_released_or_trimmed(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, spa, calls = await _linked(hass, pump={CONF_HOLD_MAX: 30})
    await _advance(hass, freezer, entry, 60, export=2000, spa=spa)
    spa.send("hold", id="dose", action="start", until=(dt_util.utcnow() + timedelta(hours=2)).isoformat())
    await hass.async_block_till_done()
    (accepted,) = spa.sent("request_result")
    assert accepted["trimmed"] is True
    assert dt_util.parse_datetime(accepted["until"]) == (dt_util.utcnow() + timedelta(minutes=30)).replace(microsecond=0)
    spa.send("hold", id="dose", action="release")
    await hass.async_block_till_done()
    assert spa.results("hold")[-1] == ("ended", "released")
    await _advance(hass, freezer, entry, 60, imp=830, spa=spa)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]


async def test_a_hold_never_switches_the_pump_on(hass: HomeAssistant) -> None:
    entry, spa, calls = await _linked(hass)
    spa.send("hold", id="dose", action="start", until=(dt_util.utcnow() + timedelta(minutes=20)).isoformat())
    await hass.async_block_till_done()
    await _cycle(hass, entry, imp=300)
    assert calls == [] and _state(hass, entry, "load_reason", POOL) == "no_budget"


async def test_stop_notice_before_a_request_ends_unless_a_hold_covers_it(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, spa, _ = await _linked(hass)
    spa.send("run_request", id="reading", action="start", duration_s=900, reason="reading")
    await hass.async_block_till_done()
    end = dt_util.utcnow() + timedelta(seconds=900)
    await _advance(hass, freezer, entry, 300, imp=830, spa=spa)
    assert spa.sent("stop_notice") == []  # ten minutes left: more than the five of the notice
    assert dt_util.parse_datetime(spa.sent("load_plan")[-1]["running_until"]) == end.replace(microsecond=0)
    await _advance(hass, freezer, entry, 360, imp=830, spa=spa)
    (notice,) = spa.sent("stop_notice")
    assert notice["reason"] == "request_end" and dt_util.parse_datetime(notice["at"]) == end.replace(microsecond=0)
    await _advance(hass, freezer, entry, 60, imp=830, spa=spa)
    assert len(spa.sent("stop_notice")) == 1  # once per stop

    # The same with a hold that covers the end of the request: no notice.
    await _advance(hass, freezer, entry, 600, imp=300, spa=spa)
    spa.received.clear()
    spa.send("run_request", id="reading", action="start", duration_s=600, reason="reading")
    spa.send("hold", id="dose", action="start", until=(dt_util.utcnow() + timedelta(minutes=30)).isoformat())
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 480, imp=830, spa=spa)
    assert spa.sent("stop_notice") == []


async def test_stop_notice_when_the_surplus_goes(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """On surplus nothing can be foreseen: the notice goes out when the switch-off delay starts."""
    entry, spa, calls = await _linked(hass, pump={CONF_OFF_DELAY: 120})
    await _advance(hass, freezer, entry, 60, export=2000, spa=spa)
    assert calls == [("turn_on", POOL)] and spa.sent("stop_notice") == []
    await _advance(hass, freezer, entry, 30, imp=830, spa=spa)
    (notice,) = spa.sent("stop_notice")
    assert notice["reason"] == "no_surplus"
    assert calls == [("turn_on", POOL)]


# ----------------------------------------------------------------------
# safety_stop
# ----------------------------------------------------------------------


async def test_safety_stop_and_release(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Off at once, whatever the minimum on time; nothing switches it on; released by the participant."""
    entry, spa, calls = await _linked(hass, pump={CONF_MIN_ON: 30})
    await _advance(hass, freezer, entry, 60, export=2000, spa=spa)
    assert calls == [("turn_on", POOL)]
    spa.send("safety_stop", action="stop", reason="dry_run")
    await hass.async_block_till_done()
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert spa.results() == [("accepted", None)]
    memory = _memory(entry)
    assert (memory.stopped, memory.stopped_by, memory.switched_off) == ("dry_run", SPA, False)
    assert (DOMAIN, f"load_safety_stop_{PUMP}") in ir.async_get(hass).issues

    # Surplus, a run request, a hold: nothing goes over it.
    await _advance(hass, freezer, entry, 120, export=3000, spa=spa)
    spa.send("run_request", id="boost", action="start", duration_s=600, reason="frost")
    spa.send("hold", id="h", action="start", until=(dt_util.utcnow() + timedelta(minutes=5)).isoformat())
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 120, export=3000, spa=spa)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    assert spa.results()[1:] == [("rejected", "safety_stop")] * 2
    assert _state(hass, entry, "load_state", POOL) == "blocked"
    assert _state(hass, entry, "load_reason", POOL) == "safety_stop"
    assert hass.states.get(_entity(hass, f"{PUMP}_load_state")).attributes["safety_stop"] == "dry_run"

    spa.send("safety_stop", action="release")
    await hass.async_block_till_done()
    assert spa.results()[-1] == ("ended", "released")
    assert (DOMAIN, f"load_safety_stop_{PUMP}") not in ir.async_get(hass).issues
    await _advance(hass, freezer, entry, 60, export=3000, spa=spa)
    assert calls[-1] == ("turn_on", POOL) and _memory(entry).stopped is None


async def test_safety_stop_survives_a_reload_and_the_user_acknowledges_it(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, spa, _calls = await _linked(hass)
    await _advance(hass, freezer, entry, 60, export=2000, spa=spa)
    spa.send("safety_stop", action="stop", reason="dry_run")
    await hass.async_block_till_done()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    _switches(hass)
    assert _memory(entry).stopped == "dry_run"
    # Also with the session gone: the stop is SolarSplit's until someone ends it.
    spa.cooperative = False
    spa.heartbeat()
    await _advance(hass, freezer, entry, 60, export=3000)
    assert hass.states.get(POOL).state == "off"
    assert _state(hass, entry, "load_reason", POOL) == "safety_stop"

    await hass.services.async_call(
        "button", "press", {"entity_id": _entity(hass, f"{PUMP}_acknowledge_stop", "button")}, blocking=True
    )
    await hass.async_block_till_done()
    assert _memory(entry).stopped is None
    await _advance(hass, freezer, entry, 60, export=3000)
    assert hass.states.get(POOL).state == "on"


# ----------------------------------------------------------------------
# Arbitration with the water heater
# ----------------------------------------------------------------------


async def _with_tank(hass: HomeAssistant, **settings: Any):
    tank = FakeTankWise(hass, capabilities=("urgency", "capacity_now"))
    entry, spa, calls = await _linked(hass, **settings)
    assert {s.domain: s.state for s in entry.runtime_data.coordination.sessions.values()} == {
        tank.domain: "cooperative", SPA: "cooperative",
    }
    return entry, spa, tank, calls


@pytest.mark.usefixtures("tankwise_domain")
async def test_hot_water_at_risk_breaks_the_hold(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, spa, tank, calls = await _with_tank(hass)
    await _advance(hass, freezer, entry, 60, export=2000, spa=spa)
    spa.send("hold", id="dose", action="start", until=(dt_util.utcnow() + timedelta(minutes=30)).isoformat())
    await hass.async_block_till_done()
    await _advance(hass, freezer, entry, 60, imp=830, spa=spa)
    assert calls == [("turn_on", POOL)] and _state(hass, entry, "load_reason", POOL) == "hold"

    tank.data("urgency", {"level": "critical", "reason": "appointments", "until": None})
    await hass.async_block_till_done()
    tank.heartbeat()
    await _advance(hass, freezer, entry, 60, imp=830, spa=spa)
    assert spa.results("hold") == [("accepted", None), ("ended", "water_heater_priority")]
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]
    # While it lasts, a new hold or a run is rejected with the same reason.
    spa.send("hold", id="dose", action="start", until=(dt_util.utcnow() + timedelta(minutes=30)).isoformat())
    spa.send("run_request", id="dose", action="start", duration_s=600, reason="dose")
    await hass.async_block_till_done()
    assert spa.results()[-2:] == [("rejected", "water_heater_priority")] * 2


@pytest.mark.usefixtures("tankwise_domain")
async def test_a_frost_run_goes_ahead_even_with_hot_water_at_risk(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, spa, tank, calls = await _with_tank(hass)
    tank.data("urgency", {"level": "critical", "reason": "demand", "until": None})
    await hass.async_block_till_done()
    await _cycle(hass, entry, imp=300)
    spa.send("run_request", id="frost", action="start", duration_s=3600, reason="frost")
    await hass.async_block_till_done()
    assert spa.results() == [("accepted", None)] and calls == [("turn_on", POOL)]
    tank.heartbeat()
    await _advance(hass, freezer, entry, 600, imp=830, spa=spa)
    assert calls == [("turn_on", POOL)] and _state(hass, entry, "load_reason", POOL) == "run_request"


@pytest.mark.usefixtures("tankwise_domain")
async def test_hot_water_at_risk_goes_first_whatever_the_priorities(hass: HomeAssistant) -> None:
    """The pump has priority 1 and its own urgency; the heater in critical is still walked first."""
    entry, spa, tank, _ = await _with_tank(hass)
    spa.send("urgency", level="critical", reason="orp_low", until=None, kind="water_quality")
    await hass.async_block_till_done()
    hass.states.async_set(HEATER_POWER, "1200", {"unit_of_measurement": "W"})
    await _cycle(hass, entry, export=100)
    assert entry.runtime_data.data.decision.desired[PUMP] is True  # urgent, priority 1: the pump first
    tank.data("urgency", {"level": "critical", "reason": "demand", "until": None})
    await hass.async_block_till_done()
    await _cycle(hass, entry, export=100)
    decision = entry.runtime_data.data.decision
    assert _state(hass, entry, "load_reason", "switch.water_heater") == "full_power"
    assert decision.desired[PUMP] is False  # what the heater leaves is not enough for the pump


@pytest.mark.usefixtures("tankwise_domain")
async def test_cooperative_order_decides_a_tie(hass: HomeAssistant) -> None:
    """Same priority: the pump first by default, the heater first when chosen."""
    for order, first in ((None, PUMP), (ORDER_REGULABLE_FIRST, _sid("switch.water_heater"))):
        settings = {} if order is None else {CONF_COOPERATIVE_ORDER: order}
        tank = FakeTankWise(hass, entry_id=f"01KTANK{len(settings)}")
        entry, _ = await _setup_heater(
            hass, power=1000, loads=[_load("Pool", POOL, 530, 1), _heater(1)],
            **{CONF_COOPERATIVE_MODE: True, **settings},
        )
        spa = FakeParticipant(hass, entry_id=f"01KSPA{len(settings)}")
        spa.hello()
        tank.hello()
        await hass.async_block_till_done()
        await _cycle(hass, entry, export=300)
        coordinator = entry.runtime_data
        states = sorted(
            (coordinator._load_state(load, True, dt_util.utcnow().timestamp()) for load in coordinator.loads),
            key=lambda state: state.order,
        )
        assert states[0].id == first, order
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.config_entries.async_remove(entry.entry_id)
        await hass.async_block_till_done()


# ----------------------------------------------------------------------
# Outside a cooperative session nothing changes
# ----------------------------------------------------------------------


async def test_outside_cooperative_everything_is_as_before(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Proposed: the entities rule, the requests are not even answered, the pump follows the surplus."""
    # In the morning: late in the day the plan would fill the five hours missing from the grid at once.
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=10))
    hass.states.async_set(MINIMUM, "5")
    entry, spa, calls = await _linked(hass, cooperative=False, pump={CONF_MIN_ENTITY: MINIMUM})
    assert _session(entry).state == "proposed"
    spa.send("load_need", guaranteed_h=1.0, maximum_h=2.0, deadline=None, done_h=0.0)
    spa.send("run_request", id="boost", action="start", duration_s=1800, reason="boost")
    spa.send("hold", id="h", action="start", until=(dt_util.utcnow() + timedelta(minutes=5)).isoformat())
    spa.send("safety_stop", action="stop", reason="dry_run")
    spa.send("urgency", level="critical", reason="x", until=None, kind="water_quality")
    await hass.async_block_till_done()
    await _cycle(hass, entry, imp=300)
    assert [m["type"] for m in spa.received] == ["hello"]
    assert calls == [] and _memory(entry).stopped is None
    assert entry.runtime_data.objectives[PUMP].minimum == 5
    assert entry.runtime_data.switched == {}
    await _advance(hass, freezer, entry, 60, export=2000)
    assert calls == [("turn_on", POOL)]
    await _advance(hass, freezer, entry, 60, imp=830)
    assert calls == [("turn_on", POOL), ("turn_off", POOL)]

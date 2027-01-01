"""Coordination with TankWise (phases 2 and 3 of docs/coordination-protocol.md).

TankWise is simulated: a loaded config entry of its domain and a peer that only talks
through the `energy_coordination` events, as the real one does.
"""

from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.solarsplit.const import CONF_COOPERATIVE_MODE, DOMAIN
from custom_components.solarsplit.coordination import EVENT_COORDINATION

from .test_coordinator import (
    HEATER,
    LIMIT,
    MODE,
    POOL,
    _charger,
    _charger_draws,
    _cycle,
    _entity,
    _heater,
    _limits,
    _load,
    _setup_heater,
)
from .test_coordinator import _state as _load_state

# Every test here runs with TankWise's old domain and with its new one (conftest.py).
pytestmark = pytest.mark.usefixtures("tankwise_domain")

PEER_ID = "01KPEERTANKWISE00000000000"
MANUAL = "switch.diverter_manual_mode"


class FakeTankWise:
    """TankWise's side of the protocol, driven by the test."""

    domain = "tankwise"  # the `tankwise_domain` fixture runs a test with each of TankWise's domains

    def __init__(
        self, hass: HomeAssistant, *, cooperative: bool = True, versions: tuple[int, ...] = (1,),
        entities: tuple[str, ...] = (MANUAL, MODE), entry_id: str = PEER_ID, capabilities: tuple[str, ...] = (),
        domain: str | None = None,
    ) -> None:
        self.hass = hass
        self.domain = domain or type(self).domain
        self.capabilities = capabilities
        self.entry_id = entry_id
        self.cooperative = cooperative
        self.versions = versions
        self.entities = entities
        self.received: list[dict[str, Any]] = []
        self.entry = MockConfigEntry(domain=self.domain, entry_id=entry_id, state=ConfigEntryState.LOADED)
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
            "protocol": max(self.versions), "type": kind, "sender": self.domain, "entry_id": self.entry_id,
            "to": to, "sent_at": "2026-12-03T10:00:00+00:00", "payload": payload,
        })

    def hello(self, reply: bool = False, to: str | None = None) -> None:
        self._fire("hello", {
            "versions": list(self.versions), "capabilities": list(self.capabilities), "cooperative": self.cooperative,
            "regulator_entities": list(self.entities), "reply": reply,
        }, to)

    def heartbeat(self) -> None:
        self._seq += 1
        self._fire("heartbeat", {"seq": self._seq, "cooperative": self.cooperative, "maintenance": False})

    def bye(self) -> None:
        self._fire("bye", {})

    def data(self, kind: str, payload: dict[str, Any]) -> None:
        self._fire(kind, payload)

    def sent(self, kind: str) -> list[dict[str, Any]]:
        return [message for message in self.received if message["type"] == kind]


async def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float = 60) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def _sensor(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    return _entity(hass, f"{entry.entry_id}_coordination")


def _coordination(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    return hass.states.get(_sensor(hass, entry)).state


def _issues(hass: HomeAssistant) -> set[str]:
    return {
        name for (domain, issue_id) in ir.async_get(hass).issues
        for name in ("cooperative_available", "coordination_incompatible")
        if domain == DOMAIN and issue_id.startswith(name)
    }


async def test_alone_it_never_leaves_independent(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Without TankWise: independent, no message on the bus, no issue."""
    events: list[Event] = []
    hass.bus.async_listen(EVENT_COORDINATION, events.append)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    for _ in range(10):
        await _tick(hass, freezer)
    state = hass.states.get(_sensor(hass, entry))
    assert state.state == "independent"
    assert state.attributes["agreed_version"] is None
    assert state.attributes["last_heartbeat"] is None
    assert state.attributes["cooperative_enabled"] is True
    assert events == []
    assert _issues(hass) == set()


async def test_option_is_off_by_default(hass: HomeAssistant) -> None:
    entry, _ = await _setup_heater(hass)
    assert entry.runtime_data.settings[CONF_COOPERATIVE_MODE] is False
    assert hass.states.get(_sensor(hass, entry)).attributes["cooperative_enabled"] is False


async def test_both_with_cooperative_off_only_propose(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Both on the same heater, the option off here: proposed and a notice, nothing else."""
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass)
    assert len(peer.sent("hello")) == 1
    assert _coordination(hass, entry) == "proposed"
    assert _issues(hass) == {"cooperative_available"}
    assert entry.runtime_data.settings[CONF_COOPERATIVE_MODE] is False  # never enabled by itself
    for _ in range(3):
        peer.heartbeat()
        await _tick(hass, freezer)
    assert _coordination(hass, entry) == "proposed"


async def test_both_enabled_hello_and_cooperative(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Hello with the regulator's entities, version 1 agreed, cooperative; a heartbeat every 60 s."""
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    (hello,) = peer.sent("hello")
    assert hello["protocol"] == 1 and hello["sender"] == DOMAIN and hello["entry_id"] == entry.entry_id
    assert hello["payload"]["versions"] == [1]
    assert hello["payload"]["cooperative"] is True
    # The regulator's entities, and since 0.13.0 the entity of every relay load too.
    assert hello["payload"]["regulator_entities"] == sorted([LIMIT, MODE, POOL])
    assert _coordination(hass, entry) == "cooperative"
    assert _issues(hass) == set()

    peer.heartbeat()
    await _tick(hass, freezer)
    await _tick(hass, freezer)
    beats = peer.sent("heartbeat")
    assert [beat["payload"]["seq"] for beat in beats] == [1, 2]
    attributes = hass.states.get(_sensor(hass, entry)).attributes
    assert attributes["agreed_version"] == 1
    assert attributes["last_heartbeat"] is not None
    assert attributes["last_message"]["type"] == "heartbeat"
    assert attributes["peer"] == {"domain": peer.domain, "entry_id": PEER_ID}
    assert attributes["peer_cooperative"] is True


async def test_incompatible_versions(hass: HomeAssistant) -> None:
    """No version in common: independent and an issue, until one is agreed."""
    peer = FakeTankWise(hass, versions=(2,))
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    assert _coordination(hass, entry) == "independent"
    assert _issues(hass) == {"coordination_incompatible"}
    peer.versions = (1, 2)
    peer.hello()
    await hass.async_block_till_done()
    assert _coordination(hass, entry) == "cooperative"
    assert _issues(hass) == set()


async def test_other_water_heater_stays_independent(hass: HomeAssistant) -> None:
    FakeTankWise(hass, entities=("switch.other_manual", "select.other_mode"))
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    assert _coordination(hass, entry) == "independent"


async def test_same_regulator_device_through_other_entities(hass: HomeAssistant) -> None:
    """TankWise's manual switch and SolarSplit's limit, on the same regulator device."""
    other = MockConfigEntry(domain="esphome")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("esphome", "diverter")}
    )
    registry = er.async_get(hass)
    registry.async_get_or_create("number", "esphome", "limit", device_id=device.id, suggested_object_id="diverter_max_power")
    registry.async_get_or_create("switch", "esphome", "manual", device_id=device.id, suggested_object_id="diverter_manual_mode")
    FakeTankWise(hass, entities=(MANUAL,))
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    assert _coordination(hass, entry) == "cooperative"


async def test_lost_heartbeat_degrades_and_recovers(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """5 min without a heartbeat: degraded; back, a new hello and cooperative again."""
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    for _ in range(4):
        await _tick(hass, freezer)
    assert _coordination(hass, entry) == "cooperative"
    await _tick(hass, freezer)
    assert _coordination(hass, entry) == "degraded"

    sent = len(peer.received)
    peer.heartbeat()
    await hass.async_block_till_done()
    (hello,) = peer.received[sent:]
    assert hello["type"] == "hello" and hello["payload"]["reply"] is False
    assert _coordination(hass, entry) == "cooperative"


async def test_reload_of_solarsplit_recovers_by_itself(hass: HomeAssistant) -> None:
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [message["type"] for message in peer.received[-2:]] == ["bye", "hello"]
    assert _coordination(hass, entry) == "cooperative"


async def test_reload_of_tankwise_recovers_by_itself(hass: HomeAssistant) -> None:
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    peer.bye()
    await hass.async_block_till_done()
    assert _coordination(hass, entry) == "degraded"
    peer.hello()
    await hass.async_block_till_done()
    assert _coordination(hass, entry) == "cooperative"


async def test_tankwise_removed_goes_back_to_independent(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    peer.bye()
    await hass.async_block_till_done()
    peer.entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    await _tick(hass, freezer)
    assert _coordination(hass, entry) == "independent"


@pytest.mark.parametrize("situation", ["alone", "proposed", "cooperative", "degraded"])
async def test_no_allocation_decision_changes(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, situation: str
) -> None:
    """The split of the surplus and the limit written are the same in every state."""
    if situation != "alone":
        peer = FakeTankWise(hass, cooperative=situation != "proposed")
    _charger_draws(hass, 750)
    entry, calls = await _setup_heater(
        hass, loads=[_charger(), _heater(), _load("Pool", POOL, 750, 3)], **{CONF_COOPERATIVE_MODE: True}
    )
    if situation == "degraded":
        peer.bye()
        await hass.async_block_till_done()
    expected = {"alone": "independent"}.get(situation, situation)
    assert _coordination(hass, entry) == expected

    # Budget 80 + 750 + 1200 - 100 = 1930: the charger keeps its 750, the heater gets 1180 (written as 1150)
    await _cycle(hass, entry, export=80)
    assert _limits(calls) == [(LIMIT, 1150)]
    assert _load_state(hass, entry, "load_reason", HEATER) == "limited"
    coordinator = entry.runtime_data
    decision = coordinator.data.decision
    names = {load.id: load.name for load in coordinator.loads}
    assert decision.budget == 1930
    assert {names[k]: v.value for k, v in decision.reasons.items()} == {
        "Charger": "variable", "Water heater": "limited", "Pool": "no_budget",
    }
    assert {names[k]: v for k, v in decision.limits.items()} == {"Water heater": 1180}
    assert coordinator.reserve == {}


async def test_incompatible_issue_stays_while_tankwise_is_there(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """No heartbeats without a common version, and the issue does not time out."""
    peer = FakeTankWise(hass, versions=(2,))
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    for _ in range(10):
        await _tick(hass, freezer)
    assert _coordination(hass, entry) == "independent"
    assert _issues(hass) == {"coordination_incompatible"}
    assert peer.sent("heartbeat") == []
    peer.entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    await _tick(hass, freezer)
    assert _issues(hass) == set()


async def test_a_second_tankwise_on_another_heater_does_not_break_the_session(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Two water heaters, two TankWise entries: the session stays with the one on SolarSplit's heater."""
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    assert _coordination(hass, entry) == "cooperative"
    other = FakeTankWise(hass, entities=("switch.other_manual",), entry_id="01KOTHERTANKWISE0000000000")
    other.hello()
    await hass.async_block_till_done()
    assert other.sent("hello")[-1]["payload"]["reply"] is True  # answered, but not adopted
    assert _coordination(hass, entry) == "cooperative"
    assert hass.states.get(_sensor(hass, entry)).attributes["peer"]["entry_id"] == PEER_ID
    for _ in range(3):
        peer.heartbeat()
        other.heartbeat()
        await _tick(hass, freezer)
    assert _coordination(hass, entry) == "cooperative"
    assert all(beat["to"] == PEER_ID for beat in peer.sent("heartbeat"))
    assert other.sent("heartbeat") == []


# ----------------------------------------------------------------------
# Phase 3: data messages
# ----------------------------------------------------------------------

SOLARSPLIT_DATA = ("solar_allocation", "surplus_forecast", "solar_state", "power_margin")
ALL_DATA = (*SOLARSPLIT_DATA, "heater_need", "capacity_now", "urgency", "solar_value", "grid_heating_plan")
URGENT = "binary_sensor.tankwise_plan_at_risk"


def _view(entry: MockConfigEntry, entity: str):
    coordinator = entry.runtime_data
    load_id = next(load.id for load in coordinator.loads if load.entity_id == entity)
    return coordinator.data.loads[load_id], load_id


async def test_hello_announces_the_data_messages(hass: HomeAssistant) -> None:
    """SolarSplit implements every data message of version 1: the nine of the water heater, as
    always, since 0.13.0 those of the switched profile and the common ones, and since 0.14.0
    the heater's grid allowance and its refusal of the sun."""
    peer = FakeTankWise(hass)
    await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    (hello,) = peer.sent("hello")
    capabilities = hello["payload"]["capabilities"]
    assert set(ALL_DATA) <= set(capabilities)
    assert set(capabilities) - set(ALL_DATA) == {
        "load_need", "run_request", "hold", "safety_stop", "request_result", "load_state", "load_plan",
        "stop_notice", "grid_allowance", "solar_opt_out",
    }


async def test_no_data_to_a_peer_that_did_not_announce_it(hass: HomeAssistant) -> None:
    """A TankWise of phase 2 announces nothing: SolarSplit sends it no data."""
    peer = FakeTankWise(hass)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    await _cycle(hass, entry, export=500)
    assert _coordination(hass, entry) == "cooperative"
    assert not any(peer.sent(kind) for kind in SOLARSPLIT_DATA)


async def test_data_messages_sent_in_cooperative_mode(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Solar state, power margin, the heater's allocation and the surplus forecast."""
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    await _cycle(hass, entry, export=500)
    for kind in SOLARSPLIT_DATA:
        (message,) = peer.sent(kind)
        assert message["to"] == PEER_ID and message["protocol"] == 1
    state = peer.sent("solar_state")[0]["payload"]
    assert state == {"production": True, "mode": "normal", "shadow": False}
    margin = peer.sent("power_margin")[0]["payload"]
    assert set(margin) == {"margin_w", "grid_fill_w"}
    allocation = peer.sent("solar_allocation")[0]["payload"]
    assert allocation["now_w"] == 1200
    assert allocation["priority"] == 2  # behind the pool
    forecast = peer.sent("surplus_forecast")[0]["payload"]
    assert set(forecast) == {"hours", "reserved_if_not_urgent"}
    assert 24 < len(forecast["hours"]) <= 48
    assert all(set(hour) == {"expected_w", "reserved_w"} for hour in forecast["hours"].values())

    # A minute later the allocation goes with the heartbeat, and today's energy has grown.
    freezer.tick(timedelta(seconds=61))
    peer.heartbeat()
    await _cycle(hass, entry, export=500)
    allocations = peer.sent("solar_allocation")
    assert len(allocations) == 2
    assert allocations[1]["payload"]["today_kwh"] > 0


async def test_no_data_when_proposed(hass: HomeAssistant) -> None:
    """Cooperative mode off here: nothing is sent and TankWise's data is not used."""
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(hass)
    peer.data("urgency", {"level": "critical", "reason": "demand", "until": None})
    await _cycle(hass, entry, export=500)
    assert _coordination(hass, entry) == "proposed"
    assert not any(peer.sent(kind) for kind in SOLARSPLIT_DATA)
    view, _ = _view(entry, HEATER)
    assert view.effective_priority == 2


async def test_critical_urgency_replaces_the_urgency_entity(hass: HomeAssistant) -> None:
    """Cooperative: TankWise's urgency message rules; degraded: the entity again."""
    hass.states.async_set(URGENT, "on")
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(
        hass, loads=[_load("Pool", POOL, 750, 1), _heater(urgency_entity=URGENT, urgency_priority=1)],
        **{CONF_COOPERATIVE_MODE: True},
    )
    # No message yet: the entity stands in.
    await _cycle(hass, entry, export=500)
    assert _view(entry, HEATER)[0].effective_priority == 1

    peer.data("urgency", {"level": "none", "reason": None, "until": None})
    await _cycle(hass, entry, export=500)
    assert _view(entry, HEATER)[0].effective_priority == 2
    assert entry.runtime_data.reserve_urgent is False

    peer.data("urgency", {"level": "critical", "reason": "demand", "until": None})
    await _cycle(hass, entry, export=500)
    assert _view(entry, HEATER)[0].effective_priority == 1
    assert "urgency" in hass.states.get(_sensor(hass, entry)).attributes["data_received"]

    # TankWise unloads: degraded, and the entity rules again.
    hass.states.async_set(URGENT, "off")
    peer.bye()
    await hass.async_block_till_done()
    assert _coordination(hass, entry) == "degraded"
    await _cycle(hass, entry, export=500)
    assert _view(entry, HEATER)[0].effective_priority == 2


async def test_soon_is_not_urgency(hass: HomeAssistant) -> None:
    """Only `critical` moves the heater ahead; `soon` keeps the normal order."""
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    peer.data("urgency", {"level": "soon", "reason": "solar_needed", "until": None})
    await _cycle(hass, entry, export=500)
    assert _view(entry, HEATER)[0].effective_priority == 2


async def test_full_tank_is_saturated_at_once(hass: HomeAssistant) -> None:
    """TankWise says the tank is full: the loads behind the heater get the sun at once."""
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(
        hass, power=0, loads=[_heater(1), _load("Pool", POOL, 750, 3)], **{CONF_COOPERATIVE_MODE: True},
    )
    await _cycle(hass, entry, export=1500)
    assert not _view(entry, HEATER)[0].saturated  # without the message: wait and see

    peer.data("capacity_now", {"max_w": 0, "wanted_w": 0})
    await _cycle(hass, entry, export=1500)
    view, _ = _view(entry, HEATER)
    assert view.saturated
    assert _load_state(hass, entry, "load_reason", POOL) == "fits"


async def test_tank_that_takes_no_heat_is_saturated_at_once(hass: HomeAssistant) -> None:
    """`accepts_heat` rules over the surplus seen: false is saturated, true is not."""
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(
        hass, power=0, loads=[_heater(1), _load("Pool", POOL, 750, 3)], **{CONF_COOPERATIVE_MODE: True},
    )
    peer.data("capacity_now", {"max_w": 0, "wanted_w": 0, "accepts_heat": False, "heater_w": 1563})
    await _cycle(hass, entry, export=1500)
    assert _view(entry, HEATER)[0].saturated
    assert _load_state(hass, entry, "load_reason", POOL) == "fits"

    # TankWise is off (max_w 0), but the tank takes heat: the heater keeps its place.
    peer.data("capacity_now", {"max_w": 0, "wanted_w": 0, "accepts_heat": True, "heater_w": 1563})
    await _cycle(hass, entry, export=1500)
    assert not _view(entry, HEATER)[0].saturated
    assert _load_state(hass, entry, "load_reason", POOL) != "fits"


async def test_accepts_heat_and_element_power_reach_the_engine(hass: HomeAssistant) -> None:
    """Only from the peer of a cooperative session, and only for its heater."""
    peer = FakeTankWise(hass, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(
        hass, power=0, loads=[_heater(1), _load("Pool", POOL, 750, 3)], **{CONF_COOPERATIVE_MODE: True},
    )
    coordinator = entry.runtime_data
    assert (coordinator._peer_accepts(), coordinator._peer_rated()) == (None, None)
    peer.data("capacity_now", {"max_w": 1563, "wanted_w": 0, "accepts_heat": True, "heater_w": 1563})
    await hass.async_block_till_done()
    assert (coordinator._peer_accepts(), coordinator._peer_rated()) == (True, 1563.0)
    # Not known (no temperature), or a TankWise that does not say it: as before.
    peer.data("capacity_now", {"max_w": 1563, "wanted_w": 0, "accepts_heat": None, "heater_w": "?"})
    await hass.async_block_till_done()
    assert (coordinator._peer_accepts(), coordinator._peer_rated()) == (None, None)
    peer.data("capacity_now", {"max_w": 1563, "wanted_w": 0})
    await hass.async_block_till_done()
    assert (coordinator._peer_accepts(), coordinator._peer_rated()) == (None, None)
    # The session falls: what was received counts no more.
    peer.data("capacity_now", {"max_w": 1563, "wanted_w": 0, "accepts_heat": False, "heater_w": 1563})
    await hass.async_block_till_done()
    assert coordinator._peer_accepts() is False
    peer.bye()
    await hass.async_block_till_done()
    assert (coordinator._peer_accepts(), coordinator._peer_rated()) == (None, None)


async def test_data_from_another_entry_is_ignored(hass: HomeAssistant) -> None:
    """Data from an entry that is not the peer of the session counts for nothing."""
    FakeTankWise(hass, capabilities=ALL_DATA)
    other = FakeTankWise(hass, capabilities=ALL_DATA, entities=("select.other_mode",), entry_id="01KOTHER0000000000000000")
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    other.data("urgency", {"level": "critical", "reason": "demand", "until": None})
    await _cycle(hass, entry, export=500)
    assert _view(entry, HEATER)[0].effective_priority == 2

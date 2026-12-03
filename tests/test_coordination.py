"""Coordination with TankWise (phase 2 of docs/coordination-protocol.md).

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
from pytest_homeassistant_custom_component.common import (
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

PEER_ID = "01KPEERTANKWISE00000000000"
MANUAL = "switch.diverter_manual_mode"


class FakeTankWise:
    """TankWise's side of the protocol, driven by the test."""

    def __init__(
        self, hass: HomeAssistant, *, cooperative: bool = True, versions: tuple[int, ...] = (1,),
        entities: tuple[str, ...] = (MANUAL, MODE), entry_id: str = PEER_ID,
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.cooperative = cooperative
        self.versions = versions
        self.entities = entities
        self.received: list[dict[str, Any]] = []
        self.entry = MockConfigEntry(domain="tankwise", entry_id=entry_id, state=ConfigEntryState.LOADED)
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
            "protocol": max(self.versions), "type": kind, "sender": "tankwise", "entry_id": self.entry_id,
            "to": to, "sent_at": "2026-12-03T10:00:00+00:00", "payload": payload,
        })

    def hello(self, reply: bool = False, to: str | None = None) -> None:
        self._fire("hello", {
            "versions": list(self.versions), "capabilities": [], "cooperative": self.cooperative,
            "regulator_entities": list(self.entities), "reply": reply,
        }, to)

    def heartbeat(self) -> None:
        self._seq += 1
        self._fire("heartbeat", {"seq": self._seq, "cooperative": self.cooperative, "maintenance": False})

    def bye(self) -> None:
        self._fire("bye", {})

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
    assert hello["payload"]["regulator_entities"] == sorted([LIMIT, MODE])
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
    assert attributes["peer"] == {"domain": "tankwise", "entry_id": PEER_ID}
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

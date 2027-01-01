"""TankWise's two domains: `tankwise` up to its 0.33 and `tankwise_heater` from its 0.34.0.

SolarSplit knows both as the same participant, so an installation can move from one to
the other without touching SolarSplit. The rest of the coordination is tested with both
domains in test_coordination.py, test_heater_requests.py and test_participants.py.
"""

from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.solarsplit.const import CONF_COOPERATIVE_MODE, DOMAIN
from custom_components.solarsplit.coordination import SEED_DOMAINS

from .test_coordination import (
    ALL_DATA,
    MANUAL,
    PEER_ID,
    FakeTankWise,
    _coordination,
    _issues,
    _sensor,
    _tick,
)
from .test_coordinator import ENTRY_ID, MODE, POOL, _setup_heater

OLD, NEW = "tankwise", "tankwise_heater"
NEW_ID = "01KPEERTANKWISEHEATER00000"


def _sessions(entry: MockConfigEntry) -> dict[str, tuple[str, str]]:
    return {
        entry_id: (session.domain, session.state)
        for entry_id, session in entry.runtime_data.coordination.sessions.items()
    }


def _issue_peers(hass: HomeAssistant) -> dict[str, str]:
    return {
        issue_id: issue.translation_placeholders["peer"]
        for (domain, issue_id), issue in ir.async_get(hass).issues.items() if domain == DOMAIN
    }


async def _remove(hass: HomeAssistant, peer: FakeTankWise) -> None:
    """The user deletes TankWise's entry: it says bye while it unloads, and the entry is gone."""
    peer.bye()
    await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(peer.entry.entry_id)
    await hass.async_block_till_done()


def test_both_domains_are_tankwise() -> None:
    assert {OLD, NEW} == SEED_DOMAINS


async def test_handover_from_the_old_domain_to_the_new_one(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The old entry is deleted and the new one created: cooperative again, by itself."""
    old = FakeTankWise(hass, domain=OLD, capabilities=ALL_DATA)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    options = dict(entry.options)
    assert _sessions(entry) == {PEER_ID: (OLD, "cooperative")}

    await _remove(hass, old)
    await _tick(hass, freezer)
    assert _sessions(entry) == {}
    assert _coordination(hass, entry) == "independent"
    assert _issues(hass) == set()

    # TankWise 0.34.0 is set up: another domain and another entry. It greets at the end of its setup.
    new = FakeTankWise(hass, domain=NEW, entry_id=NEW_ID, capabilities=ALL_DATA)
    new.hello()
    await hass.async_block_till_done()
    assert _sessions(entry) == {NEW_ID: (NEW, "cooperative")}
    state = hass.states.get(_sensor(hass, entry))
    assert state.state == "cooperative"
    assert state.attributes["peer"] == {"domain": NEW, "entry_id": NEW_ID}
    assert [p["peer"]["domain"] for p in state.attributes["participants"]] == [NEW]
    assert new.sent("hello")[-1]["payload"]["reply"] is True

    # It stays that way, with nothing left of the old domain and nothing to set in SolarSplit.
    for _ in range(3):
        new.heartbeat()
        await _tick(hass, freezer)
    assert _sessions(entry) == {NEW_ID: (NEW, "cooperative")}
    assert _issues(hass) == set()
    assert dict(entry.options) == options
    assert entry.runtime_data._memory_data()["participants"] == []
    assert new.sent("heartbeat") and all(message["to"] == NEW_ID for message in new.sent("heartbeat"))


async def test_the_new_entry_may_greet_before_the_old_session_is_dropped(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The new entry is set up within the minute the old one was deleted in: one session is left."""
    old = FakeTankWise(hass, domain=OLD)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    await _remove(hass, old)
    new = FakeTankWise(hass, domain=NEW, entry_id=NEW_ID)
    new.hello()
    await hass.async_block_till_done()
    assert _sessions(entry)[NEW_ID] == (NEW, "cooperative")
    await _tick(hass, freezer)
    assert _sessions(entry) == {NEW_ID: (NEW, "cooperative")}
    assert _coordination(hass, entry) == "cooperative"
    assert _issues(hass) == set()


async def test_the_issue_of_the_old_domain_goes_with_it(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Cooperative mode off here: the notice follows the entry, and both domains are shown as TankWise."""
    old = FakeTankWise(hass, domain=OLD)
    entry, _ = await _setup_heater(hass)
    assert _issue_peers(hass) == {f"cooperative_available_{entry.entry_id}_{PEER_ID}": "TankWise"}

    await _remove(hass, old)
    await _tick(hass, freezer)
    assert _issue_peers(hass) == {}

    new = FakeTankWise(hass, domain=NEW, entry_id=NEW_ID)
    new.hello()
    await hass.async_block_till_done()
    assert _sessions(entry) == {NEW_ID: (NEW, "proposed")}
    assert _issue_peers(hass) == {f"cooperative_available_{entry.entry_id}_{NEW_ID}": "TankWise"}


async def test_a_hello_without_a_profile_from_the_new_domain_is_regulable(hass: HomeAssistant) -> None:
    """TankWise sends no `profile`: it is the water heater's, even if it also names the pump's switch."""
    peer = FakeTankWise(hass, domain=NEW, entities=(MANUAL, MODE, POOL), capabilities=ALL_DATA)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    coordinator = entry.runtime_data
    (session,) = coordinator.coordination.sessions.values()
    assert session.domain == NEW and session.peer.profile is None
    assert coordinator._session_profile(session) == "regulable"
    assert coordinator._heater_session is session
    # Nor does it send `kind`: an urgency of TankWise's is hot water.
    peer.data("urgency", {"level": "critical", "reason": "demand", "until": None})
    await hass.async_block_till_done()
    assert coordinator._urgency_of(session) == ("critical", True)


async def test_the_new_domain_is_greeted_from_the_first_day(hass: HomeAssistant) -> None:
    """Nothing saved and a TankWise that has not spoken yet: SolarSplit greets it when it starts."""
    peer = FakeTankWise(hass, domain=NEW)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    assert peer.sent("hello")[0]["payload"]["reply"] is False
    assert _sessions(entry) == {PEER_ID: (NEW, "cooperative")}


async def test_a_saved_memory_that_names_the_new_domain(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    """`participants` saved with `tankwise_heater` in it (or with the old one): loaded, and not saved twice."""
    hass_storage[f"{DOMAIN}.{ENTRY_ID}"] = {
        "version": 1, "minor_version": 1, "key": f"{DOMAIN}.{ENTRY_ID}",
        "data": {"participants": [NEW, OLD, "poolwise"]},
    }
    FakeTankWise(hass, domain=NEW)
    entry, _ = await _setup_heater(hass, **{CONF_COOPERATIVE_MODE: True})
    assert entry.entry_id == ENTRY_ID
    coordination = entry.runtime_data.coordination
    assert coordination.known_domains == {OLD, NEW, "poolwise"}
    assert _sessions(entry) == {PEER_ID: (NEW, "cooperative")}
    assert entry.runtime_data._memory_data()["participants"] == ["poolwise"]

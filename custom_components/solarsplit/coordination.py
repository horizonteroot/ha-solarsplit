"""Coordination with the integrations that manage one of SolarSplit's loads.

SolarSplit's side of docs/coordination-protocol.md: it is the coordinator, and every
other integration that manages a load (TankWise on the water heater, PoolWise on the
filtration pump, any other one that speaks the protocol) is a participant. There is one
session per participant entry, with its own state, version and data: what happens to one
changes nothing in the others. Data received from a participant is only handed out while
its session is cooperative.

No integration imports code from another: they only exchange events on the Home
Assistant bus.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from logging import getLogger
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry, issue_registry
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

_LOGGER = getLogger(__name__)

EVENT_COORDINATION = "energy_coordination"
PROTOCOL_VERSIONS: tuple[int, ...] = (1,)
HEARTBEAT_INTERVAL = timedelta(seconds=60)
HEARTBEAT_TIMEOUT = timedelta(minutes=5)

MESSAGE_HELLO = "hello"
MESSAGE_HEARTBEAT = "heartbeat"
MESSAGE_BYE = "bye"

# Data messages of the regulable profile (the water heater).
MESSAGE_HEATER_NEED = "heater_need"
MESSAGE_CAPACITY_NOW = "capacity_now"
MESSAGE_URGENCY = "urgency"
MESSAGE_SOLAR_VALUE = "solar_value"
MESSAGE_GRID_HEATING_PLAN = "grid_heating_plan"
MESSAGE_SOLAR_ALLOCATION = "solar_allocation"
MESSAGE_SURPLUS_FORECAST = "surplus_forecast"
MESSAGE_SOLAR_STATE = "solar_state"
MESSAGE_POWER_MARGIN = "power_margin"
# Data messages of the switched profile (relay loads with a daily objective), and the
# common ones.
MESSAGE_LOAD_NEED = "load_need"
MESSAGE_RUN_REQUEST = "run_request"
MESSAGE_HOLD = "hold"
MESSAGE_SAFETY_STOP = "safety_stop"
MESSAGE_REQUEST_RESULT = "request_result"
MESSAGE_LOAD_STATE = "load_state"
MESSAGE_LOAD_PLAN = "load_plan"
MESSAGE_STOP_NOTICE = "stop_notice"
# Requests of the regulable profile: import its plan takes from the grid on purpose, and
# no sun for now.
MESSAGE_GRID_ALLOWANCE = "grid_allowance"
MESSAGE_SOLAR_OPT_OUT = "solar_opt_out"

# What a participant sends, and what SolarSplit sends.
PARTICIPANT_MESSAGES: tuple[str, ...] = (
    MESSAGE_HEATER_NEED,
    MESSAGE_CAPACITY_NOW,
    MESSAGE_URGENCY,
    MESSAGE_SOLAR_VALUE,
    MESSAGE_GRID_HEATING_PLAN,
    MESSAGE_LOAD_NEED,
    MESSAGE_RUN_REQUEST,
    MESSAGE_HOLD,
    MESSAGE_SAFETY_STOP,
    MESSAGE_GRID_ALLOWANCE,
    MESSAGE_SOLAR_OPT_OUT,
)
COORDINATOR_MESSAGES: tuple[str, ...] = (
    MESSAGE_SOLAR_ALLOCATION,
    MESSAGE_SURPLUS_FORECAST,
    MESSAGE_SOLAR_STATE,
    MESSAGE_POWER_MARGIN,
    MESSAGE_REQUEST_RESULT,
    MESSAGE_LOAD_STATE,
    MESSAGE_LOAD_PLAN,
    MESSAGE_STOP_NOTICE,
)
# Requests: acted on when they arrive, not kept as "the last value".
REQUEST_MESSAGES: tuple[str, ...] = (
    MESSAGE_RUN_REQUEST, MESSAGE_HOLD, MESSAGE_SAFETY_STOP, MESSAGE_GRID_ALLOWANCE, MESSAGE_SOLAR_OPT_OUT,
)
# The nine data messages of the regulable profile come first, in the order TankWise
# and SolarSplit have always announced them.
DATA_CAPABILITIES: tuple[str, ...] = (
    MESSAGE_HEATER_NEED,
    MESSAGE_CAPACITY_NOW,
    MESSAGE_URGENCY,
    MESSAGE_SOLAR_VALUE,
    MESSAGE_GRID_HEATING_PLAN,
    MESSAGE_SOLAR_ALLOCATION,
    MESSAGE_SURPLUS_FORECAST,
    MESSAGE_SOLAR_STATE,
    MESSAGE_POWER_MARGIN,
    MESSAGE_LOAD_NEED,
    MESSAGE_RUN_REQUEST,
    MESSAGE_HOLD,
    MESSAGE_SAFETY_STOP,
    MESSAGE_REQUEST_RESULT,
    MESSAGE_LOAD_STATE,
    MESSAGE_LOAD_PLAN,
    MESSAGE_STOP_NOTICE,
    MESSAGE_GRID_ALLOWANCE,
    MESSAGE_SOLAR_OPT_OUT,
)
# A changed value is sent at most once a minute. Update cycles are not exact, so
# an interval counts as elapsed a few seconds early.
MIN_SEND_INTERVAL = timedelta(seconds=60)
SEND_TOLERANCE = timedelta(seconds=5)

URGENCY_NONE = "none"
URGENCY_SOON = "soon"
URGENCY_CRITICAL = "critical"
KIND_HOT_WATER = "hot_water"

PROFILE_REGULABLE = "regulable"
PROFILE_SWITCHED = "switched"
PROFILES = (PROFILE_REGULABLE, PROFILE_SWITCHED)

STATE_INDEPENDENT = "independent"
STATE_PROPOSED = "proposed"
STATE_COOPERATIVE = "cooperative"
STATE_DEGRADED = "degraded"
STATES = [STATE_INDEPENDENT, STATE_PROPOSED, STATE_COOPERATIVE, STATE_DEGRADED]
# The session shown when there are several: the one that most needs attention.
_ATTENTION = (STATE_DEGRADED, STATE_PROPOSED, STATE_COOPERATIVE, STATE_INDEPENDENT)

ISSUE_AVAILABLE = "cooperative_available"
ISSUE_INCOMPATIBLE = "coordination_incompatible"

# Participants SolarSplit greets on its own from the first day; the others make the
# first contact and are remembered from then on. TankWise has two domains: `tankwise`
# up to its 0.33, `tankwise_heater` from its 0.34.0. Both are the same participant.
SEED_DOMAINS: frozenset[str] = frozenset({"tankwise", "tankwise_heater"})

# Entries of the other domain that can talk (a hello is sent at the end of setup).
_PRESENT = (ConfigEntryState.LOADED, ConfigEntryState.SETUP_IN_PROGRESS)


@dataclass
class Peer:
    """A participant's entry, as its last hello described it."""

    entry_id: str
    versions: tuple[int, ...]
    version: int | None  # agreed version; None: no version in common
    capabilities: tuple[str, ...]
    cooperative: bool
    regulator_entities: tuple[str, ...]
    same_heater: bool  # it manages a device SolarSplit also manages
    last_seen: datetime
    maintenance: bool = False
    stale: bool = False  # no heartbeat for HEARTBEAT_TIMEOUT, or a bye
    profile: str | None = None  # as announced; None: not said


class Session:
    """The session with one participant entry."""

    def __init__(self, hub: Coordination, domain: str, peer: Peer) -> None:
        """Open the session a hello started."""
        self.hub = hub
        self.domain = domain  # the participant's domain
        self.peer = peer
        self.state = STATE_INDEPENDENT
        self.last_heartbeat: datetime | None = None  # last heartbeat received
        self.last_message: dict[str, Any] | None = None  # last message received
        self.was_cooperative = False
        self.seq = 0
        # Data messages: the last payload sent of each type and when, and the last
        # one received of each type and when.
        self._sent: dict[str, tuple[dict[str, Any], datetime]] = {}
        self._received: dict[str, tuple[dict[str, Any], datetime]] = {}

    @property
    def entry_id(self) -> str:
        """The participant's config entry ID."""
        return self.peer.entry_id

    @property
    def cooperative(self) -> bool:
        """Whether the session is cooperative now."""
        return self.state == STATE_COOPERATIVE

    @property
    def in_session(self) -> bool:
        """A version in common and the same device: heartbeats are exchanged."""
        return self.peer.version is not None and self.peer.same_heater

    def can_send(self, kind: str) -> bool:
        """Whether a data message of this type goes out now.

        Only in a cooperative session, only SolarSplit's own types, and only those
        the participant announced in its hello.
        """
        return (
            self.state == STATE_COOPERATIVE
            and kind in COORDINATOR_MESSAGES
            and kind in self.hub.capabilities
            and kind in self.peer.capabilities
        )

    def publish(
        self,
        kind: str,
        payload: dict[str, Any],
        *,
        every: timedelta,
        changed: Callable[[dict[str, Any], dict[str, Any]], bool] | None = None,
    ) -> bool:
        """Send a data message if it changed enough, or if `every` has elapsed.

        Call it on every update cycle with the current payload. A change goes out
        at most once a minute; `changed(old, new)` says whether it matters (by
        default, any difference). Returns True when the message was sent.
        """
        if not self.can_send(kind):
            return False
        now = dt_util.utcnow()
        if (last := self._sent.get(kind)) is not None:
            previous, at = last
            age = now - at + SEND_TOLERANCE
            moved = (
                (previous != payload) if changed is None else changed(previous, payload)
            )
            if not ((moved and age >= MIN_SEND_INTERVAL) or age >= every):
                return False
        self.hub.send(kind, payload, to=self.entry_id, version=self.peer.version)
        self._sent[kind] = (payload, now)
        return True

    def send(self, kind: str, payload: dict[str, Any]) -> bool:
        """Send a message at once (an answer, a notice); False when it cannot go out."""
        if not self.can_send(kind):
            return False
        self.hub.send(kind, payload, to=self.entry_id, version=self.peer.version)
        return True

    def received(self, kind: str) -> dict[str, Any] | None:
        """The last payload of this type from the participant; None outside cooperative."""
        if self.state != STATE_COOPERATIVE:
            return None
        found = self._received.get(kind)
        return None if found is None else found[0]

    def received_at(self, kind: str) -> datetime | None:
        """When the last payload of this type arrived; None outside cooperative."""
        if self.state != STATE_COOPERATIVE:
            return None
        found = self._received.get(kind)
        return None if found is None else found[1]

    def attributes(self) -> dict[str, Any]:
        """The session, as the Coordination sensor shows it."""
        peer = self.peer
        return {
            "agreed_version": peer.version,
            "last_heartbeat": None
            if self.last_heartbeat is None
            else self.last_heartbeat.isoformat(),
            "last_message": self.last_message,
            "peer": {"domain": self.domain, "entry_id": peer.entry_id},
            "peer_cooperative": peer.cooperative,
            "cooperative_enabled": self.hub.cooperative,
            "data_received": {
                kind: at.isoformat() for kind, (_, at) in sorted(self._received.items())
            },
        }

    def diagnostics(self) -> dict[str, Any]:
        """Data for the downloadable diagnostics."""
        peer = self.peer
        return {
            "state": self.state,
            **self.attributes(),
            "peer_detail": {
                "versions": list(peer.versions),
                "capabilities": list(peer.capabilities),
                "regulator_entities": list(peer.regulator_entities),
                "same_heater": peer.same_heater,
                "profile": peer.profile,
                "last_seen": peer.last_seen.isoformat(),
                "maintenance": peer.maintenance,
                "stale": peer.stale,
            },
            "data_sent": {
                kind: {"time": at.isoformat(), "payload": payload}
                for kind, (payload, at) in sorted(self._sent.items())
            },
            "data_received_detail": {
                kind: {"time": at.isoformat(), "payload": payload}
                for kind, (payload, at) in sorted(self._received.items())
            },
        }


class Coordination:
    """SolarSplit's sessions with every participant."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        domain: str,
        entry_id: str,
        cooperative: bool,
        regulator_entities: Callable[[str | None], Iterable[str]],
        maintenance: Callable[[], bool] = lambda: False,
        capabilities: Iterable[str] = (),
        known_domains: Iterable[str] = (),
        on_request: Callable[[Session, str, dict[str, Any]], None] | None = None,
        on_reset: Callable[[Session], None] | None = None,
        on_domain: Callable[[str], None] | None = None,
    ) -> None:
        """Set up the sessions; nothing is sent until async_start."""
        self.hass = hass
        self.domain = domain
        self.entry_id = entry_id
        self.cooperative = cooperative
        self._regulator_entities = regulator_entities
        self._maintenance = maintenance
        self.capabilities = tuple(capabilities)
        self.known_domains: set[str] = set(SEED_DOMAINS) | set(known_domains)
        self._on_request = on_request
        self._on_reset = on_reset
        self._on_domain = on_domain
        self.sessions: dict[str, Session] = {}  # by the participant's entry ID
        self._unsubs: list[CALLBACK_TYPE] = []
        self._listeners: list[Callable[[], None]] = []
        self._issues: set[str] = set()

    # ------------------------------------------------------------------
    # Life cycle
    # ------------------------------------------------------------------

    async def async_start(self) -> None:
        """Listen, start the heartbeat and greet the participants already loaded."""
        self._unsubs.append(
            self.hass.bus.async_listen(EVENT_COORDINATION, self._handle_event)
        )
        self._unsubs.append(
            async_track_time_interval(self.hass, self._tick, HEARTBEAT_INTERVAL)
        )
        if any(self._entries(domain) for domain in self.known_domains):
            self.send(MESSAGE_HELLO, self._hello_payload(reply=False))
        self._update()

    async def async_stop(self) -> None:
        """Say bye, stop listening and remove the issues of this entry."""
        for session in self.sessions.values():
            if not session.peer.stale:
                self.send(MESSAGE_BYE, {}, to=session.entry_id, version=session.peer.version)
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._listeners.clear()
        for issue_id in self._issues:
            issue_registry.async_delete_issue(self.hass, self.domain, issue_id)
        self._issues.clear()

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `listener` when a state or a last message changes."""
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    # ------------------------------------------------------------------
    # Public view
    # ------------------------------------------------------------------

    @property
    def primary(self) -> Session | None:
        """The session the Coordination sensor shows: the one that most needs attention."""
        if not self.sessions:
            return None
        return min(
            self.sessions.values(),
            key=lambda s: (_ATTENTION.index(s.state), s.domain not in SEED_DOMAINS, s.domain, s.entry_id),
        )

    @property
    def state(self) -> str:
        """State of the primary session; independent without one."""
        return STATE_INDEPENDENT if (session := self.primary) is None else session.state

    @property
    def peer(self) -> Peer | None:
        """Peer of the primary session."""
        return None if (session := self.primary) is None else session.peer

    def session_of(self, domain: str) -> Session | None:
        """The first session in the best state with a participant of this domain."""
        found = [s for s in self.sessions.values() if s.domain == domain]
        return min(found, key=lambda s: _ATTENTION.index(s.state) if s.state != STATE_COOPERATIVE else -1, default=None)

    def cooperative_sessions(self) -> list[Session]:
        """Every cooperative session, in a stable order."""
        return sorted((s for s in self.sessions.values() if s.cooperative), key=lambda s: (s.domain, s.entry_id))

    def attributes(self) -> dict[str, Any]:
        """Attributes of the Coordination sensor."""
        session = self.primary
        base = {
            "agreed_version": None, "last_heartbeat": None, "last_message": None, "peer": None,
            "peer_cooperative": None, "cooperative_enabled": self.cooperative, "data_received": {},
        } if session is None else session.attributes()
        return {
            **base,
            "participants": [
                {"state": s.state, "profile": s.peer.profile, **s.attributes()}
                for s in sorted(self.sessions.values(), key=lambda s: (s.domain, s.entry_id))
            ],
        }

    def diagnostics(self) -> dict[str, Any]:
        """Data for the downloadable diagnostics."""
        return {
            "state": self.state,
            "cooperative_enabled": self.cooperative,
            "regulator_entities": sorted(self._own_entities()),
            "known_domains": sorted(self.known_domains),
            "sessions": {entry_id: session.diagnostics() for entry_id, session in sorted(self.sessions.items())},
        }

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    def send(
        self, kind: str, payload: dict[str, Any], to: str | None = None, version: int | None = None
    ) -> None:
        """Put a message on the bus."""
        self.hass.bus.async_fire(
            EVENT_COORDINATION,
            {
                "protocol": max(PROTOCOL_VERSIONS) if kind == MESSAGE_HELLO else (version or 1),
                "type": kind,
                "sender": self.domain,
                "entry_id": self.entry_id,
                "to": to,
                "sent_at": dt_util.utcnow().isoformat(),
                "payload": payload,
            },
        )

    def _hello_payload(self, reply: bool) -> dict[str, Any]:
        return {
            "versions": list(PROTOCOL_VERSIONS),
            "capabilities": list(self.capabilities),
            "cooperative": self.cooperative,
            "regulator_entities": sorted(self._own_entities()),
            "reply": reply,
        }

    @callback
    def _handle_event(self, event: Event) -> None:
        data = event.data
        sender, entry_id, kind = (
            data.get("sender"),
            data.get("entry_id"),
            data.get("type"),
        )
        if not isinstance(sender, str) or sender == self.domain or not isinstance(entry_id, str):
            return  # our own messages, or a malformed one
        if data.get("to") not in (None, self.entry_id):
            return
        if entry_id not in self._entries(sender):
            _LOGGER.debug(
                "Ignoring %s from %s %s: not a loaded entry", kind, sender, entry_id
            )
            return
        payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
        now = dt_util.utcnow()
        if kind == MESSAGE_HELLO:
            self._on_hello(sender, entry_id, payload, now)
        elif kind == MESSAGE_HEARTBEAT:
            self._on_heartbeat(entry_id, payload, now)
        elif kind == MESSAGE_BYE:
            self._on_bye(entry_id)
        elif kind in PARTICIPANT_MESSAGES:
            if not self._on_data(entry_id, kind, payload, now):
                return
        else:
            return  # a message type of a later version: ignored
        if (session := self.sessions.get(entry_id)) is not None:
            session.last_message = {"type": kind, "sender": sender, "time": now.isoformat()}
        self._update()
        if kind in REQUEST_MESSAGES and session is not None and self._on_request is not None:
            self._on_request(session, kind, payload)

    def _on_hello(self, sender: str, entry_id: str, payload: dict[str, Any], now: datetime) -> None:
        versions = tuple(
            int(v) for v in payload.get("versions", ()) if isinstance(v, int)
        )
        common = set(versions) & set(PROTOCOL_VERSIONS)
        entities = tuple(
            str(e) for e in payload.get("regulator_entities", ()) if isinstance(e, str)
        )
        profile = payload.get("profile") if isinstance(payload.get("profile"), str) else None
        # The device is looked for among the loads of the participant's profile: a
        # regulable load for the water heater's, a relay load for a switched one.
        kind = profile if profile in PROFILES else (PROFILE_REGULABLE if sender in SEED_DOMAINS else None)
        peer = Peer(
            entry_id=entry_id,
            versions=versions,
            version=max(common) if common else None,
            capabilities=tuple(str(c) for c in payload.get("capabilities", ())),
            cooperative=bool(payload.get("cooperative", False)),
            regulator_entities=entities,
            same_heater=self._same_device(entities, kind),
            last_seen=now,
            profile=profile,
        )
        # A hello opens or renews the session: the other side may have lost what it
        # had, so everything is sent again, and what it sent before is dropped until
        # it sends it again.
        if (session := self.sessions.get(entry_id)) is None:
            session = self.sessions[entry_id] = Session(self, sender, peer)
        else:
            session.peer = peer
            session._sent.clear()
            session._received.clear()
        if self._on_reset is not None:
            self._on_reset(session)
        if peer.same_heater and sender not in self.known_domains:
            self.known_domains.add(sender)
            if self._on_domain is not None:
                self._on_domain(sender)
        if not payload.get("reply", False):
            self.send(MESSAGE_HELLO, self._hello_payload(reply=True), to=entry_id)

    def _on_data(
        self, entry_id: str, kind: str, payload: dict[str, Any], now: datetime
    ) -> bool:
        """Keep a data message from a participant in session; False: ignored."""
        session = self.sessions.get(entry_id)
        if (
            session is None
            or session.peer.stale
            or not session.in_session
            or kind not in self.capabilities
        ):
            return False
        if kind not in REQUEST_MESSAGES:
            session._received[kind] = (payload, now)
        return True

    def _on_heartbeat(
        self, entry_id: str, payload: dict[str, Any], now: datetime
    ) -> None:
        session = self.sessions.get(entry_id)
        if session is None or session.peer.stale:
            # No session with it, or a lost one: a new hello, and its reply restores it.
            self.send(MESSAGE_HELLO, self._hello_payload(reply=False), to=entry_id)
            return
        peer = session.peer
        peer.last_seen = now
        peer.cooperative = bool(payload.get("cooperative", peer.cooperative))
        peer.maintenance = bool(payload.get("maintenance", False))
        session.last_heartbeat = now

    def _on_bye(self, entry_id: str) -> None:
        if (session := self.sessions.get(entry_id)) is not None:
            session.peer.stale = True

    @callback
    def _tick(self, now: datetime) -> None:
        """Every 60 s: send the heartbeats and check the participants'."""
        for session in list(self.sessions.values()):
            peer = session.peer
            if peer.entry_id not in self._entries(session.domain):
                peer.stale = True  # its entry is gone (removed, disabled, failed)
            elif not peer.stale and session.in_session:
                if dt_util.utcnow() - peer.last_seen >= HEARTBEAT_TIMEOUT:
                    _LOGGER.info(
                        "No heartbeat from %s for %s", session.domain, HEARTBEAT_TIMEOUT
                    )
                    peer.stale = True
                else:
                    session.seq += 1
                    self.send(
                        MESSAGE_HEARTBEAT,
                        {
                            "seq": session.seq,
                            "cooperative": self.cooperative,
                            "maintenance": self._in_maintenance(),
                        },
                        to=peer.entry_id,
                        version=peer.version,
                    )
        self._update()

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------

    def _evaluate(self, session: Session) -> str:
        peer = session.peer
        if peer.version is None or not peer.same_heater:
            return STATE_INDEPENDENT
        if peer.stale:
            if session.was_cooperative and peer.entry_id in self._entries(session.domain):
                return STATE_DEGRADED
            return STATE_INDEPENDENT
        if self.cooperative and peer.cooperative:
            return STATE_COOPERATIVE
        return STATE_PROPOSED

    @callback
    def _update(self) -> None:
        for entry_id, session in list(self.sessions.items()):
            state = self._evaluate(session)
            if state != STATE_COOPERATIVE:
                session._received.clear()
                session._sent.clear()
            elif session.state != STATE_COOPERATIVE:
                session._sent.clear()  # a new cooperative session: send everything
            if state == STATE_COOPERATIVE:
                session.was_cooperative = True
            elif state in (STATE_INDEPENDENT, STATE_PROPOSED):
                session.was_cooperative = False
            if state != session.state:
                _LOGGER.info(
                    "Coordination with %s: %s -> %s", session.domain, session.state, state
                )
            session.state = state
            if state == STATE_INDEPENDENT and session.peer.stale:
                del self.sessions[entry_id]  # a lost session that is not degraded is over
        self._update_issues()
        for listener in list(self._listeners):
            listener()

    def _update_issues(self) -> None:
        wanted: dict[str, tuple[str, str]] = {}
        for session in self.sessions.values():
            peer = session.peer
            if session.state == STATE_PROPOSED and not self.cooperative:
                wanted[self._issue_id(ISSUE_AVAILABLE, session)] = (ISSUE_AVAILABLE, session.domain)
            if peer.version is None and peer.same_heater:
                wanted[self._issue_id(ISSUE_INCOMPATIBLE, session)] = (ISSUE_INCOMPATIBLE, session.domain)
        for issue_id in self._issues - set(wanted):
            issue_registry.async_delete_issue(self.hass, self.domain, issue_id)
        for issue_id, (key, domain) in wanted.items():
            issue_registry.async_create_issue(
                self.hass,
                self.domain,
                issue_id,
                is_fixable=False,
                severity=issue_registry.IssueSeverity.WARNING,
                translation_key=key,
                translation_placeholders={"peer": _TITLES.get(domain, domain)},
            )
        self._issues = set(wanted)

    def _issue_id(self, issue: str, session: Session) -> str:
        return f"{issue}_{self.entry_id}_{session.entry_id}"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _entries(self, domain: str) -> set[str]:
        """IDs of a domain's entries that are loaded or being set up."""
        return {
            entry.entry_id
            for entry in self.hass.config_entries.async_entries(domain)
            if entry.state in _PRESENT
        }

    def _own_entities(self, profile: str | None = None) -> set[str]:
        return {entity for entity in self._regulator_entities(profile) if entity}

    def _same_device(self, theirs: Iterable[str], profile: str | None = None) -> bool:
        """The same entity, or entities of the same device, among the loads of a profile."""
        ours, theirs = self._own_entities(profile), set(theirs)
        if ours & theirs:
            return True
        registry = entity_registry.async_get(self.hass)

        def devices(entities: set[str]) -> set[str]:
            found = set()
            for entity_id in entities:
                if (
                    entry := registry.async_get(entity_id)
                ) is not None and entry.device_id:
                    found.add(entry.device_id)
            return found

        return bool(devices(ours) & devices(theirs))

    def _in_maintenance(self) -> bool:
        return bool(self._maintenance())


_TITLES = {
    "tankwise": "TankWise", "tankwise_heater": "TankWise", "poolwise": "PoolWise", "solarsplit": "SolarSplit",
}

"""Binary sensors: maintenance in progress, export limited, and whether an on-demand load has an active request."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import SolarSplitConfigEntry
from .entity import SolarSplitEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: SolarSplitConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the maintenance sensor, and a request sensor to every on-demand load."""
    coordinator = entry.runtime_data
    async_add_entities([MaintenanceSensor(coordinator, "maintenance")])
    if coordinator.export_entities:
        async_add_entities([ExportLimitedSensor(coordinator, "export_limited")])
    for load in coordinator.loads:
        if load.on_demand:
            async_add_entities([RequestSensor(coordinator, "request", load)], config_subentry_id=load.id)


class RequestSensor(SolarSplitEntity, BinarySensorEntity):
    """On while someone else has switched the load on and nobody else has switched it off."""

    @property
    def is_on(self) -> bool:
        """Whether the request is active."""
        return self.coordinator.memory[self.load.id].request


class ExportLimitedSensor(SolarSplitEntity, BinarySensorEntity):
    """On while the inverter's export is limited, by SolarSplit or by something else (docs/export-control.md)."""

    @property
    def is_on(self) -> bool:
        """Whether the export is limited now."""
        return self.coordinator.data.export.limited

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Why, the phase of a limit SolarSplit manages (free, limited, measuring or releasing), what
        shadow mode would do, the limit in % when the actuator is one, what the confirmation entity
        says, the release still to be confirmed, and whether a limit is suspected."""
        export = self.coordinator.data.export
        since = export.pending_since
        return {
            "reason": export.reason, "phase": export.phase, "would_limit": export.would_limit,
            "limit_percent": None if export.percent is None else round(export.percent, 1),
            "confirmation": export.confirmation,
            "release_pending_since": None if since is None else dt_util.utc_from_timestamp(since).isoformat(),
            "release_attempts": export.attempts,
            "limit_suspected": export.suspected,
        }


class MaintenanceSensor(SolarSplitEntity, BinarySensorEntity):
    """On during a maintenance window: readings are not learned from, and `blocking` says nothing is switched."""

    @property
    def is_on(self) -> bool:
        """Whether a maintenance window is in force."""
        return self.coordinator.data.maintenance is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Why (entity, unavailable or restart), until when (None while it lasts), which devices, and
        whether no load is switched meanwhile (the maintenance entity, and its margin)."""
        window = self.coordinator.data.maintenance
        if window is None:
            return {"source": None, "until": None, "devices": [], "blocking": False}
        until = None if window.until is None else dt_util.as_local(dt_util.utc_from_timestamp(window.until)).isoformat()
        return {
            "source": window.source, "until": until, "devices": list(window.devices), "blocking": window.blocking,
        }

"""Sensors: budget, assigned power, reserved surplus, mode, grid source, last decision and the day's metrics; per
load, state, reason, time on today, learned power and, with a minimum, its objective (pending hours, deadline and
estimated cost)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import SolarSplitConfigEntry
from .const import CONF_BACKUP_GRID_SENSOR, CONF_BUY_PRICE_SENSOR, GRID_SOURCES
from .coordination import STATES as COORDINATION_STATES
from .coordinator import LOAD_STATES, MODES, CycleResult, LoadView
from .engine import Action, Reason
from .entity import SolarSplitEntity
from .export_control import REASONS as EXPORT_REASONS
from .learning import MIN_MEASUREMENTS

ACTION_OPTIONS = [action.value for action in Action]
REASON_OPTIONS = [reason.value for reason in Reason]
# Energy sensors of the day and the total of the metrics each one shows.
ENERGY_FIELDS = {
    "solar_used_today": "solar_used", "avoidable_spill_today": "spill_avoidable",
    "grid_with_sun_today": "grid_with_sun", "curtailed_today": "curtailed",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: SolarSplitConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the loop sensors and the sensors of every load."""
    coordinator = entry.runtime_data
    async_add_entities([
        PowerSensor(coordinator, "budget"),
        PowerSensor(coordinator, "assigned_power"),
        ReservedSurplusSensor(coordinator, "reserved_surplus"),
        ModeSensor(coordinator, "mode"),
        DecisionSensor(coordinator, "last_decision"),
        CoordinationSensor(coordinator, "coordination"),
        GridSourceSensor(coordinator, "grid_source"),
        EnergyTodaySensor(coordinator, "solar_used_today"),
        EnergyTodaySensor(coordinator, "avoidable_spill_today"),
        EnergyTodaySensor(coordinator, "grid_with_sun_today"),
        PercentSensor(coordinator, "solar_use"),
        PercentSensor(coordinator, "objectives_met"),
        PercentSensor(coordinator, "day_score"),
    ])
    if coordinator.settings[CONF_BACKUP_GRID_SENSOR] is not None:
        async_add_entities([GridDifferenceSensor(coordinator, "grid_difference")])
    if coordinator.export_entities:
        async_add_entities([
            ExportReasonSensor(coordinator, "export_reason"),
            CurtailmentSensor(coordinator, "curtailment"),
            EnergyTodaySensor(coordinator, "curtailed_today"),
        ])
    if coordinator.settings[CONF_BUY_PRICE_SENSOR] is not None:
        async_add_entities([SavingsSensor(coordinator, "savings_today")])
    for load in coordinator.loads:
        async_add_entities(
            [
                LoadStateSensor(coordinator, "load_state", load),
                LoadReasonSensor(coordinator, "load_reason", load),
                OnTodaySensor(coordinator, "on_today", load),
            ],
            config_subentry_id=load.id,
        )
        if load.circuit_sensor:
            async_add_entities([LearnedPowerSensor(coordinator, "learned_power", load)], config_subentry_id=load.id)
        if load.has_minimum:
            async_add_entities(
                [
                    PendingSensor(coordinator, "objective_pending", load),
                    DeadlineSensor(coordinator, "objective_deadline", load),
                    CostSensor(coordinator, "objective_cost", load),
                ],
                config_subentry_id=load.id,
            )


class PowerSensor(SolarSplitEntity, SensorEntity):
    """Available budget or power assigned to managed loads."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        """Value of the last cycle; the budget is unknown without grid readings."""
        data: CycleResult = self.coordinator.data
        return data.decision.budget if self._attr_translation_key == "budget" else data.assigned_w

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Budget: the smoothed grid reading it comes from, in W (none while it is missing or frozen)."""
        if self._attr_translation_key != "budget":
            return None
        data: CycleResult = self.coordinator.data
        return {
            "grid_import": None if data.import_w is None else round(data.import_w),
            "grid_export": None if data.export_w is None else round(data.export_w),
        }


class ReservedSurplusSensor(SolarSplitEntity, SensorEntity):
    """Surplus the loads ahead of the water heater count on, now and per hour of the plans.

    For TankWise, so it does not count on sun the water heater will not get. Attributes:
    - `hours`: {local hour start (ISO 8601 with offset): W}, today and tomorrow as far as the
      plans go. An hour that is not listed reserves 0 W. A planned part of an hour is spread
      over what is left of it (the mean W).
    - `loads`: {local hour start: [load names]}, the loads that reserve in each hour.
    - `reference_load`: the regulable load the others are ahead of (the water heater).
    - `reference_urgent`: it is urgent now, so nothing is ahead of it and nothing is reserved.
    - `hours_if_not_urgent`: like `hours`, as if the reference load were not urgent (the same
      when it is not). TankWise plans with it, so asking for priority does not undo its reason.
    """

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float:
        """W reserved in the current hour."""
        local = dt_util.as_local(dt_util.utc_from_timestamp(self.coordinator.data.time))
        hour = local.replace(minute=0, second=0, microsecond=0).timestamp()
        reserve = self.coordinator.reserve.get(hour)
        return 0.0 if reserve is None else reserve.watts

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """W and loads per hour, the reference load, whether it is urgent, and the W if it were not."""
        coordinator = self.coordinator
        names = {load.id: load.name for load in coordinator.loads}
        return {
            "hours": {_iso(start): reserve.watts for start, reserve in coordinator.reserve.items()},
            "loads": {
                _iso(start): [names.get(load_id, load_id) for load_id in reserve.loads]
                for start, reserve in coordinator.reserve.items()
            },
            "reference_load": names.get(coordinator.reserve_reference),
            "reference_urgent": coordinator.reserve_urgent,
            "hours_if_not_urgent": {
                _iso(start): reserve.watts for start, reserve in coordinator.reserve_if_not_urgent.items()
            },
        }


class ModeSensor(SolarSplitEntity, SensorEntity):
    """Normal, zero injection or paused."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = MODES

    @property
    def native_value(self) -> str:
        """Mode of the last cycle."""
        return self.coordinator.data.mode


class ExportReasonSensor(SolarSplitEntity, SensorEntity):
    """Why the export is limited: the price, the user, something else, or none (docs/export-control.md)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = EXPORT_REASONS

    @property
    def native_value(self) -> str:
        """Reason of the last cycle."""
        return self.coordinator.data.export.reason


class CurtailmentSensor(SolarSplitEntity, SensorEntity):
    """Solar power the inverter is estimated to hold back while its export is limited."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        """W held back; 0 while not limited, unknown while limited and not estimable."""
        value = self.coordinator.data.export.curtailed_w
        return None if value is None else round(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The production possible now, the learned forecast factor, and what probing offers the loads."""
        export = self.coordinator.data.export
        return {
            "possible": None if export.possible_w is None else round(export.possible_w),
            "forecast_factor": round(export.factor, 3),
            "offered": round(export.offered_w),
            "retry_at": None if export.retry_at is None else _iso(export.retry_at),
        }


class GridSourceSensor(SolarSplitEntity, SensorEntity):
    """Where the grid reading comes from: the main sensors, the backup one, or none of them."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_options = GRID_SOURCES

    @property
    def native_value(self) -> str:
        """Source of the last cycle's grid reading."""
        return self.coordinator.data.grid_source

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Times the reading moved to the backup sensor today."""
        return {"backup_switches_today": self.coordinator.data.backup_switches}


class GridDifferenceSensor(SolarSplitEntity, SensorEntity):
    """Mean difference between the main grid meter and the backup one. Only with a backup sensor."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        """W, main less backup with import positive, over 30 minutes; unknown without 20 minutes of both."""
        value = self.coordinator.data.grid_difference
        return None if value is None else round(value)


class CoordinationSensor(SolarSplitEntity, SensorEntity):
    """State of the coordination with the participants (docs/coordination-protocol.md)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_options = COORDINATION_STATES
    _unrecorded_attributes = frozenset({"last_message"})

    async def async_added_to_hass(self) -> None:
        """Follow the coordination state, not only the control cycle."""
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.coordination.async_add_listener(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        """The coordination state is known even when a cycle fails."""
        return True

    @property
    def native_value(self) -> str:
        """Independent, proposed, cooperative or degraded."""
        return self.coordinator.coordination.state

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Agreed version, last heartbeat and last message received, and the heater's requests in force."""
        return {**self.coordinator.coordination.attributes(), **self.coordinator.heater_requests()}


class TodaySensor(SolarSplitEntity, SensorEntity):
    """Base of the totals of the day (docs/metrics.md): they start again at local midnight."""

    _attr_state_class = SensorStateClass.TOTAL

    @property
    def last_reset(self) -> datetime:
        """Local midnight of the day the total refers to."""
        day = dt_util.parse_date(self.coordinator.metrics.day.date) or dt_util.now().date()
        return dt_util.start_of_local_day(day)


class EnergyTodaySensor(TodaySensor):
    """Energy of the day: solar used by the managed loads, avoidable spill, grid they took with sun, or curtailed."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _unrecorded_attributes = frozenset({"loads"})
    @property
    def native_value(self) -> float:
        """kWh since local midnight."""
        return round(getattr(self.coordinator.metrics.day, ENERGY_FIELDS[self._attr_translation_key]), 3)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Solar used: the production and each load's share. Avoidable spill: all the spill, the blocked part and
        the causes. Grid with sun: the causes."""
        metrics = self.coordinator.metrics
        day = metrics.day
        if self._attr_translation_key == "solar_used_today":
            return {
                "production": None if day.production is None else round(day.production, 3),
                "loads": metrics.load_breakdown(),
            }
        if self._attr_translation_key == "curtailed_today":
            return {"average_7d": metrics.average("curtailed", 3)}
        if self._attr_translation_key == "avoidable_spill_today":
            return {
                "spill_total": round(day.spill_total, 3),
                "spill_while_blocked": round(day.spill_while_blocked, 3),
                "causes": metrics.spill_causes,
            }
        if self._attr_translation_key == "grid_with_sun_today":
            return {"causes": metrics.grid_causes}
        return None


class SavingsSensor(TodaySensor):
    """What the solar energy used by the managed loads saved today. Only with a buy price sensor."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_suggested_display_precision = 2

    @property
    def native_unit_of_measurement(self) -> str:
        """The currency of Home Assistant."""
        return self.hass.config.currency

    @property
    def native_value(self) -> float | None:
        """Savings since local midnight; unknown until a price could be read."""
        savings = self.coordinator.metrics.day.savings
        return None if savings is None else round(savings, 3)


class PercentSensor(SolarSplitEntity, SensorEntity):
    """Solar use, objectives met or day score, in % (docs/metrics.md)."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _unrecorded_attributes = frozenset({"loads", "history"})

    @property
    def native_value(self) -> float | None:
        """Today's value; unknown when it cannot be told (no surplus yet, no load with an objective)."""
        value = getattr(self.coordinator.metrics, self._attr_translation_key)
        return None if value is None else round(value * 100, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The mean of the last days; the objectives of every load; the weights and the last days of the score."""
        metrics = self.coordinator.metrics
        attributes: dict[str, Any] = {"average_7d": metrics.average(self._attr_translation_key)}
        if self._attr_translation_key == "objectives_met":
            attributes["loads"] = metrics.load_breakdown()
        elif self._attr_translation_key == "day_score":
            attributes |= {
                "use_weight": metrics.use_weight,
                "objectives_weight": metrics.objectives_weight,
                "history": [{k: v for k, v in day.items() if k != "loads"} for day in metrics.history],
            }
        return attributes


class DecisionSensor(SolarSplitEntity, SensorEntity):
    """What the last cycle did, or would have done in shadow mode."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ACTION_OPTIONS

    @property
    def native_value(self) -> str:
        """Action of the last cycle."""
        return self.coordinator.data.decision.action.value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Load, reason, budget and whether it was only simulated; and the last switch decided, with its time.

        The state goes back to `none` in the next cycle; `last_action`, `last_load`,
        `last_reason`, `last_time` and `last_shadow` keep the last switch-on or
        switch-off (none before the first one).
        """
        data: CycleResult = self.coordinator.data
        names = {load.id: load.name for load in self.coordinator.loads}
        last = self.coordinator.last_switch or {}
        return {
            "load": names.get(data.decision.load_id),
            "reason": data.decision.reason.value,
            "budget": None if data.decision.budget is None else round(data.decision.budget),
            "shadow": data.shadow,
            "maintenance": None if data.maintenance is None else data.maintenance.source,
            "last_action": last.get("action"),
            "last_load": names.get(last.get("load")),
            "last_reason": last.get("reason"),
            "last_time": _iso(last.get("time")),
            "last_shadow": last.get("shadow"),
        }


class LoadSensor(SolarSplitEntity, SensorEntity):
    """Base of the per-load sensors."""

    _attr_device_class = SensorDeviceClass.ENUM

    @property
    def view(self) -> LoadView | None:
        """This load in the last cycle."""
        return self.coordinator.data.loads.get(self.load.id)

    @property
    def available(self) -> bool:
        """Available while the cycle covers this load."""
        return super().available and self.view is not None


class LoadStateSensor(LoadSensor):
    """On, off, waiting, blocked, manual, unmanaged or unavailable."""

    _attr_options = LOAD_STATES

    @property
    def native_value(self) -> str:
        """State of the load."""
        return self.view.state

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Power counted and effective priority; a regulable load's limit and saturation; a grid-feed load's grid.

        A load SolarSplit switches also says since when it is blocked by an external
        switch-off (`blocked_since`) and when that block ends (`blocked_until`; none while
        it is not blocked, or when the block is kept across days).
        The grid of a grid-feed load is in W as it is published: positive is import, negative
        is export. `virtual_grid` is `grid` plus `reserve_ahead`.
        """
        attributes: dict[str, Any] = {
            "power": round(self.view.power), "effective_priority": self.view.effective_priority,
        }
        if self.load.switched:
            attributes["blocked_since"] = _iso(self.view.blocked_since)
            attributes["blocked_until"] = _iso(self.view.blocked_until)
            # What the integration that looks after the load asked for (cooperative mode).
            attributes["safety_stop"] = self.view.stopped
            attributes["run_until"] = _iso(self.view.run_until)
            attributes["hold_until"] = _iso(self.view.hold_until)
        if self.load.regulable:
            attributes["limit"] = None if self.view.limit is None else round(self.view.limit)
            attributes["saturated"] = self.view.saturated
        if (feed := self.view.feed) is not None:
            attributes |= {
                "grid": None if feed.real is None else round(feed.real),
                "reserve_ahead": round(feed.reserve),
                "reserve_loads": feed.sources,
                "virtual_grid": None if feed.virtual is None else round(feed.virtual),
                "publishing": feed.publishing,
                "min_start_power": round(feed.minimum),
                "available": feed.available,
                "saturated": self.view.saturated,
            }
        return attributes


class LoadReasonSensor(LoadSensor):
    """Why the load is in its state."""

    _attr_options = REASON_OPTIONS

    @property
    def native_value(self) -> str:
        """Reason code; the UI translates it."""
        return self.view.reason.value


class OnTodaySensor(LoadSensor):
    """Hours the load has been on today, by SolarSplit's own count of its state."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 2

    @property
    def native_value(self) -> float:
        """Hours on today."""
        return round(self.view.on_today, 4)


class LearnedPowerSensor(SolarSplitEntity, SensorEntity):
    """Power learned from the jumps of the load's circuit when it switches."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        """Mean of the valid measurements; unknown before the first one."""
        learned = self.coordinator.memory[self.load.id].learned
        return round(sum(learned) / len(learned), 1) if learned else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Number of measurements, time of the last one and whether it replaces the nominal power."""
        memory = self.coordinator.memory[self.load.id]
        last = memory.learned_at
        return {
            "measurements": len(memory.learned),
            "last_measurement": None if last is None else dt_util.utc_from_timestamp(last).isoformat(),
            "in_use": len(memory.learned) >= MIN_MEASUREMENTS and self.load.power_sensor is None,
        }


def _iso(timestamp: float | None) -> str | None:
    return None if timestamp is None else dt_util.as_local(dt_util.utc_from_timestamp(timestamp)).isoformat()


class ObjectiveSensor(LoadSensor):
    """Base of the objective sensors of a load with a minimum."""

    _attr_device_class = None

    @property
    def available(self) -> bool:
        """Available while the cycle has the load's objective."""
        return super().available and self.view.objective is not None


class PendingSensor(ObjectiveSensor):
    """Hours missing to the minimum in the objective's day."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    @property
    def native_value(self) -> float | None:
        """Pending hours; unknown when the minimum or the hours done cannot be read."""
        pending = self.view.objective.pending
        return None if pending is None else round(pending, 4)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Hours done, minimum, maximum and start of the objective's day."""
        objective = self.view.objective

        def hours(value: float | None) -> float | None:
            return None if value is None else round(value, 4)

        return {
            "done": hours(objective.done),
            "minimum": hours(objective.minimum),
            "maximum": hours(objective.maximum),
            "day_start": _iso(objective.day_start),
        }


class DeadlineSensor(ObjectiveSensor):
    """Time by which the minimum must be met."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        """Deadline; unknown when its entity cannot be read."""
        deadline = self.view.objective.deadline
        return None if deadline is None else dt_util.utc_from_timestamp(deadline)


class CostSensor(ObjectiveSensor):
    """Estimated cost of meeting the minimum, with the plan of hours and prices."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_suggested_display_precision = 2

    @property
    def native_unit_of_measurement(self) -> str:
        """The currency of Home Assistant."""
        return self.hass.config.currency

    @property
    def native_value(self) -> float | None:
        """Cost of the plan: surplus hours at the sell price, grid hours at the buy price; unknown without prices."""
        if (plan := self.view.plan) is None:
            return 0.0 if self.view.objective.pending == 0 else None
        cost = plan.cost
        return None if cost is None else round(cost, 4)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Planned hours with their prices, hours bought from the grid, hours that do not fit, and whether priced."""
        plan = self.view.plan
        if plan is None:
            return {
                "plan": [], "grid_hours": 0.0, "grid_kwh": 0.0, "short_hours": 0.0, "priced": None,
                "surplus_source": None, "provisional": self.coordinator.provisional,
                "maintenance": None if self.coordinator.window is None else self.coordinator.window.source,
            }
        return {
            "plan": [
                {
                    "start": _iso(slot.start), "hours": slot.hours, "kwh": slot.kwh, "grid": slot.grid,
                    "buy": slot.buy, "sell": slot.sell, "price": slot.price, "cost": slot.cost,
                    "estimated": slot.estimated, "source": slot.source,
                }
                for slot in plan.slots
            ],
            "grid_hours": round(plan.grid_h, 4),
            "grid_kwh": round(plan.grid_kwh, 4),
            "short_hours": plan.short_h,
            "priced": plan.priced,
            "surplus_source": plan.source,
            "provisional": self.coordinator.provisional,
            "maintenance": None if self.coordinator.window is None else self.coordinator.window.source,
        }

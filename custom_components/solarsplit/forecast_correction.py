"""Hour-by-hour correction of the solar forecast, learned from the real production.

A forecast is wrong in a different way at each hour of the day: a shadow early in the
morning makes it far too high there, while the afternoon may run above or below it from
one day to the next. `HourlyCorrection` keeps, per local date and hour, the Wh produced
and the Wh the original forecast gave, and works out one factor per hour of the day.

A factor is used only once it has proved itself: with enough days, and only if every
day, corrected with the factor of the other days, ends up closer to the production than
the original forecast did. Otherwise the hour keeps the original forecast (factor 1).

The time without solar production counts as measured too, as long as the forecast gives
sun to the hour: producing little or nothing then is the error to learn. Only a missing
reading, a production that may be held back or an hour outside the forecast is left out.

Pure, with no Home Assistant imports: times are timestamps in seconds.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from statistics import median
from typing import Any

HOURS = 24
CORRECTION_DAYS = 14  # days kept
MIN_DAYS = 4  # valid days an hour needs before it is corrected
MIN_FORECAST_WH = 50.0  # a day with less forecast in the hour says nothing about it
MIN_COVERAGE = 0.9  # share of an hour that must have been measured
FACTOR_RANGE = (0.0, 1.5)


def _clamp(value: float) -> float:
    return min(max(value, FACTOR_RANGE[0]), FACTOR_RANGE[1])


@dataclass(frozen=True)
class HourFactor:
    """What is known about one hour of the day."""

    days: int = 0  # valid days
    factor: float | None = None  # median of production / forecast, limited; None without valid days
    applied: bool = False  # it has enough days and it improves on the original forecast
    error_raw: float | None = None  # Wh, sum over the days of |production - forecast|
    error_corrected: float | None = None  # ...of |production - forecast x factor of the other days|

    @property
    def value(self) -> float:
        """The factor the plan uses: 1 unless the correction is applied."""
        return self.factor if self.applied and self.factor is not None else 1.0


def hour_factor(samples: list[tuple[float, float]]) -> HourFactor:
    """The factor of one hour from its (produced Wh, forecast Wh) of each day."""
    valid = [(produced, forecast) for produced, forecast in samples if forecast >= MIN_FORECAST_WH]
    if not valid:
        return HourFactor()
    ratios = [produced / forecast for produced, forecast in valid]
    factor = _clamp(median(ratios))
    error_raw = sum(abs(produced - forecast) for produced, forecast in valid)
    if len(valid) < 2:
        return HourFactor(1, round(factor, 4), False, round(error_raw, 1), None)
    # Each day is judged with the factor the other days give: the correction must have
    # been right about days it had not seen.
    error_corrected = sum(
        abs(produced - forecast * _clamp(median(ratios[:index] + ratios[index + 1:])))
        for index, (produced, forecast) in enumerate(valid)
    )
    return HourFactor(
        len(valid), round(factor, 4), len(valid) >= MIN_DAYS and error_corrected < error_raw,
        round(error_raw, 1), round(error_corrected, 1),
    )


@dataclass
class HourlyCorrection:
    """Production against the original forecast, per local date and hour.

    `days` maps a local date to 24 cells, each None or [produced Wh, forecast Wh] of an
    hour measured almost whole. `open` is the hour being measured. The factors only
    change when an hour is closed (`close`), so they stay put within the hour.
    """

    days: dict[str, list[list[float] | None]] = field(default_factory=dict)
    # {start, day, hour, wh, forecast (Wh x s), seconds}
    open: dict[str, Any] | None = None
    hours: tuple[HourFactor, ...] = field(default_factory=lambda: tuple(HourFactor() for _ in range(HOURS)))

    def __post_init__(self) -> None:
        self._refresh()

    def add(self, start: float, day: str, hour: int, pv_w: float, forecast_wh: float, seconds: float) -> None:
        """Add one cycle of the hour that starts at `start`: the production now and the hour's original forecast.

        Call it while the production read is the possible one (the export free, no
        maintenance, a valid reading) and the forecast gives sun to the hour, with or without
        solar production: an hour at dawn that the forecast gives 1842 Wh to and that stays
        in the shade must count with the little it produces. What is not added is time not
        measured, and an hour short of it is dropped.
        """
        if seconds <= 0 or not 0 <= hour < HOURS:
            return
        self.close(start)
        if self.open is None:
            self.open = {"start": start, "day": day, "hour": hour, "wh": 0.0, "forecast": 0.0, "seconds": 0.0}
        self.open["wh"] += max(pv_w, 0.0) * seconds / 3600
        self.open["forecast"] += max(forecast_wh, 0.0) * seconds
        self.open["seconds"] += seconds

    def close(self, start: float) -> bool:
        """Close the hour being measured if it is not the one that starts at `start`; True if the factors changed."""
        cell = self.open
        if cell is None or cell["start"] == start:
            return False
        self.open = None
        if cell["seconds"] < MIN_COVERAGE * 3600:
            return False  # measured in part: dropped
        cells = self.days.setdefault(cell["day"], [None] * HOURS)
        forecast = cell["forecast"] / cell["seconds"]
        # An hour that comes twice (the clocks go back) adds up: its ratio still holds.
        before = cells[cell["hour"]] or [0.0, 0.0]
        cells[cell["hour"]] = [round(before[0] + cell["wh"], 1), round(before[1] + forecast, 1)]
        for old in sorted(self.days)[:-CORRECTION_DAYS]:
            del self.days[old]
        self._refresh()
        return True

    def _refresh(self) -> None:
        self.hours = tuple(
            hour_factor([
                (cells[hour][0], cells[hour][1])
                for _, cells in sorted(self.days.items()) if cells[hour] is not None
            ])
            for hour in range(HOURS)
        )

    @property
    def factors(self) -> tuple[float, ...]:
        """The factor of every hour of the day: 1 where the correction is not applied."""
        return tuple(hour.value for hour in self.hours)

    def corrected(self, forecast: Mapping[float, float], tz: tzinfo) -> dict[float, float]:
        """The forecast (Wh per local hour start) with each hour multiplied by its factor."""
        factors = self.factors
        return {
            start: wh * factors[datetime.fromtimestamp(start, tz).hour] for start, wh in forecast.items()
        }

    def diagnostics(self) -> dict[str, dict[str, Any]]:
        """Per hour with data: valid days, the factor worked out, whether it is applied and both errors."""
        return {
            f"{hour:02d}": {
                "days": info.days, "factor": info.factor, "applied": info.applied,
                "error_wh": info.error_raw, "error_corrected_wh": info.error_corrected,
            }
            for hour, info in enumerate(self.hours) if info.days
        }

    def as_dict(self) -> dict[str, Any]:
        """Everything to save."""
        return {"days": self.days, "open": self.open}

    @classmethod
    def restore(cls, data: Mapping[str, Any] | None) -> HourlyCorrection:
        """Bring back what `as_dict` saved; empty from a memory that has none."""
        days: dict[str, list[list[float] | None]] = {}
        for day, cells in ((data or {}).get("days") or {}).items():
            if not isinstance(cells, list) or len(cells) != HOURS:
                continue
            days[str(day)] = [
                [float(cell[0]), float(cell[1])] if isinstance(cell, list) and len(cell) == 2 else None
                for cell in cells
            ]
        saved = (data or {}).get("open")
        keys = ("start", "day", "hour", "wh", "forecast", "seconds")
        opened = dict(saved) if isinstance(saved, dict) and all(key in saved for key in keys) else None
        return cls(days, opened)

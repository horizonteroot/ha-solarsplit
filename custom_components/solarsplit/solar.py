"""Solar production with a time hysteresis, so one odd reading does not change the mode.

Production starts once the reading has said so for `on_delay` without a break, and
ends once it has said there is none for `off_delay`. An unknown reading counts as
no production, like before, but it must last as long as any other. The first
usable reading is taken as it is: nobody watched before it. No Home Assistant
imports: times are seconds on any clock.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SolarTracker:
    """Follows the production reading, cycle by cycle."""

    on_delay: float = 120.0  # s of production seen before it counts
    off_delay: float = 300.0  # s without production seen before it counts
    solar: bool | None = None  # None: no usable reading yet
    _since: float | None = None  # since when the reading contradicts `solar`

    def update(self, now: float, reading: bool | None) -> bool:
        """Whether there is production after this cycle's reading (None: unknown)."""
        if self.solar is None:
            if reading is None:
                return False
            self.solar = reading
            return reading
        seen = bool(reading)
        if seen == self.solar:
            self._since = None
            return self.solar
        if self._since is None:
            self._since = now
        if now - self._since >= (self.on_delay if seen else self.off_delay):
            self.solar, self._since = seen, None
        return self.solar

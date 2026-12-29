"""Difference between the main grid meter and the backup one, while both give valid readings.

Two meters never agree to the watt, but a difference that stays for half an hour says one
of them is wrong. `MeterDifference` keeps the signed difference of every cycle (main less
backup, import positive) and its 30-minute mean, and tells when a notice is due. It only
observes: nothing here goes back into a decision, and no reading is corrected.

Pure, with no Home Assistant imports: times are seconds on any clock.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

WINDOW = 1800.0  # s the mean covers
MIN_VALID = 1200.0  # s of valid readings the window needs; with less, the mean is unknown
CLEAR_RATIO = 0.7  # the notice goes away below this share of the threshold


def signed(reading: tuple[float, float] | None) -> float | None:
    """Grid power in W from (export, import): import positive. None when the reading is not usable."""
    return None if reading is None else reading[1] - reading[0]


@dataclass
class MeterDifference:
    """The moving mean of the difference between two meters, and the notice it raises."""

    samples: deque[tuple[float, float, float]] = field(default_factory=deque)  # (time, W, s it stands for)
    noticed: bool = False  # the notice is up

    def add(self, now: float, main: float | None, backup: float | None, seconds: float) -> None:
        """Add one cycle. A reading that is missing is not 0 W: the cycle is left out."""
        while self.samples and self.samples[0][0] <= now - WINDOW:
            self.samples.popleft()
        if main is None or backup is None or seconds <= 0:
            return
        self.samples.append((now, main - backup, seconds))

    def reset(self) -> None:
        """Forget everything (there is no backup meter)."""
        self.samples.clear()
        self.noticed = False

    @property
    def value(self) -> float | None:
        """Mean W over the window, main less backup; None without enough valid readings in it."""
        valid = sum(seconds for _, _, seconds in self.samples)
        if valid < MIN_VALID:
            return None
        return sum(watts * seconds for _, watts, seconds in self.samples) / valid

    def notice(self, threshold: float) -> bool:
        """Whether the notice is up: above the threshold, until it falls below 70 % of it. 0: never.

        While the mean is unknown the notice stays as it was.
        """
        if threshold <= 0:
            self.noticed = False
        elif (value := self.value) is not None:
            if abs(value) > threshold:
                self.noticed = True
            elif abs(value) < threshold * CLEAR_RATIO:
                self.noticed = False
        return self.noticed

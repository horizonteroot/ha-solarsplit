"""Shared fixtures."""

import pytest
from homeassistant.core import HomeAssistant

pytest_plugins = "pytest_homeassistant_custom_component"

EXPORT = "sensor.export"
IMPORT = "sensor.import"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture(autouse=True)
def grid(hass: HomeAssistant) -> None:
    """Grid sensors with no surplus and no import."""
    hass.states.async_set(EXPORT, "0", {"unit_of_measurement": "W"})
    hass.states.async_set(IMPORT, "0", {"unit_of_measurement": "W"})


@pytest.fixture(autouse=True)
def no_startup_window(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """No start-up window: an input without a state is used as it is from the first cycle.

    Most tests set an entity unknown on purpose and look at what the loop does with it.
    The tests of the window itself are marked `startup_window` and keep it.
    """
    if "startup_window" not in request.keywords:
        monkeypatch.setattr("custom_components.solarsplit.coordinator.STARTUP_WAIT", 0)

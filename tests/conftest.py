"""Shared fixtures."""

import importlib
import sys

import pytest
from homeassistant.core import HomeAssistant

try:
    import pytest_homeassistant  # noqa: F401

    @pytest.fixture
    def hass_config_dir(hass_tmp_config_dir: str) -> str:
        """Use a temporary configuration folder, not one written under tests/."""
        return hass_tmp_config_dir

except ImportError:
    # Home Assistant before 2026.11 has no `pytest-homeassistant`: the tests run there with
    # `pytest-homeassistant-custom-component`, which gives the same helpers under its own name.
    _OLD = "pytest_homeassistant_custom_component"
    sys.modules["pytest_homeassistant"] = importlib.import_module(_OLD)
    for _module in ("common", "typing"):
        sys.modules[f"pytest_homeassistant.{_module}"] = importlib.import_module(f"{_OLD}.{_module}")

EXPORT = "sensor.export"
IMPORT = "sensor.import"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test (the older test package needs to be told)."""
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


@pytest.fixture(params=["tankwise", "tankwise_heater"])
def tankwise_domain(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    """Run a test with each of TankWise's domains: `tankwise` up to its 0.33, `tankwise_heater` from 0.34.0."""
    from .test_coordination import FakeTankWise

    monkeypatch.setattr(FakeTankWise, "domain", request.param)
    return request.param

"""The card: bundle served, Lovelace resource and what the card reads from the integration."""

from __future__ import annotations

import json
import os
from datetime import timedelta
from http import HTTPStatus
from pathlib import Path
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    CLIENT_ID,
    MockUser,
    async_mock_service,
)
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from custom_components.solarsplit import frontend
from custom_components.solarsplit.const import (
    CONF_BUY_PRICE_SENSOR,
    CONF_DEADLINE,
    CONF_EXPORT_MODE,
    CONF_EXPORT_SWITCH,
    CONF_HVAC_MODE,
    CONF_MIN_HOURS,
    CONF_ON_DEMAND,
    CONF_PV_SENSOR,
    CONF_SELL_PRICE_SENSOR,
    DOMAIN,
    EXPORT_MODE_MANAGE,
)
from custom_components.solarsplit.websocket import LOAD_ENTITIES, LOOP_ENTITIES

from .test_coordinator import AC, ENTRY_ID, POOL, _cycle, _entity, _load, _setup

ROOT = Path(__file__).parents[1]
COMPONENT = ROOT / "custom_components" / DOMAIN
MANIFEST = json.loads((COMPONENT / "manifest.json").read_text())
# What the demo of the card (frontend/demo) takes as the format of `solarsplit/day`.
DAY_FORMAT = ROOT / "frontend" / "demo" / "day-format.json"


def _resources(hass: HomeAssistant) -> list[str]:
    return [item["url"] for item in hass.data["lovelace"].resources.async_items()]


def _texts(language: str) -> dict[str, Any]:
    return json.loads((COMPONENT / "translations" / f"{language}.json").read_text())["entity"]


def test_bundle_is_committed_and_defines_the_card() -> None:
    bundle = frontend.BUNDLE.read_text()
    for element in ("solarsplit-card", "solarsplit-card-editor"):
        assert f'"{element}"' in bundle
    # Nothing is loaded from elsewhere: no CDN, no fonts, no lazy chunks.
    assert "import(" not in bundle
    for outside in ("cdn", "unpkg", "googleapis", "http://", "@import"):
        assert outside not in bundle.lower(), outside


def test_bundle_parses_on_old_browsers() -> None:
    """No ES2021 operators: Chromium older than 85 rejects the whole file."""
    bundle = frontend.BUNDLE.read_text()
    for operator in ("??=", "||=", "&&="):
        assert operator not in bundle


def test_card_uses_the_names_of_the_integration() -> None:
    """The websocket commands, the keys and the attributes the card reads exist here."""
    bundle = frontend.BUNDLE.read_text()
    for name in (
        "solarsplit/entries", "solarsplit/day", "managed_loads", "effective_priority",
        "last_action", "last_load", "last_reason", "last_time", "last_shadow", "history",
        *LOOP_ENTITIES, "load_state", "load_reason", "objective_pending", "managed", "priority", "request",
    ):
        assert name in bundle, name


def test_card_names_every_code_as_the_integration_does() -> None:
    """The sentence of the card is written in the browser: its names of the codes are the translations."""
    bundle = frontend.BUNDLE.read_text()
    for language in ("en", "es"):
        sensor = _texts(language)["sensor"]
        names = {
            **sensor["load_state"]["state"],
            **sensor["load_reason"]["state"],
            **sensor["mode"]["state"],
            **sensor["last_decision"]["state"],
        }
        for code, name in names.items():
            assert json.dumps(name, ensure_ascii=False)[1:-1] in bundle, (language, code, name)


def test_frontend_version_follows_the_manifest() -> None:
    package = json.loads((ROOT / "frontend" / "package.json").read_text())
    assert package["version"] == MANIFEST["version"]
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text())
    assert lock["version"] == lock["packages"][""]["version"] == MANIFEST["version"]


def test_manifest_declares_what_serving_the_card_needs() -> None:
    assert {"http", "websocket_api"} <= set(MANIFEST["dependencies"])
    assert {"frontend", "lovelace"} <= set(MANIFEST["after_dependencies"])


async def test_bundle_is_served(hass: HomeAssistant, hass_client: ClientSessionGenerator) -> None:
    await _setup(hass)
    client = await hass_client()
    response = await client.get(frontend.CARD_URL)
    assert response.status == HTTPStatus.OK
    assert "javascript" in response.headers["Content-Type"]
    assert "solarsplit-card" in await response.text()


async def test_the_url_carries_the_version(hass: HomeAssistant) -> None:
    """A new version (or bundle) is a new URL: the browser fetches it again."""
    await _setup(hass)
    url = hass.data[frontend.DATA_FRONTEND]
    path, _, tag = url.partition("?v=")
    assert path == "/solarsplit/solarsplit-card.js"
    version, _, digest = tag.rpartition("-")
    assert version == MANIFEST["version"]
    assert digest == frontend._bundle_hash() and len(digest) == 10


async def test_lovelace_resource_is_added_once_and_removed_with_the_entry(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "lovelace", {})
    resources = hass.data["lovelace"].resources
    await resources.async_create_item({"res_type": "module", "url": "/local/other-card.js"})
    entry = await _setup(hass)

    urls = _resources(hass)
    assert len(urls) == 2
    ours = next(url for url in urls if url.startswith(frontend.CARD_URL))
    assert ours == hass.data[frontend.DATA_FRONTEND]

    # A reload does not add it again.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _resources(hass) == urls

    # The entry takes the resource with it; the others stay.
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _resources(hass) == ["/local/other-card.js"]


async def test_resource_of_an_older_version_is_updated(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "lovelace", {})
    resources = hass.data["lovelace"].resources
    for tag in ("0.10.0-old1", "old2"):
        await resources.async_create_item({"res_type": "module", "url": f"{frontend.CARD_URL}?v={tag}"})
    await _setup(hass)
    assert _resources(hass) == [hass.data[frontend.DATA_FRONTEND]]


async def test_setup_works_without_lovelace(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert "lovelace" not in hass.data
    assert await hass.config_entries.async_remove(entry.entry_id)


async def test_the_last_switch_stays_on_the_decision_sensor(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The state goes back to `none` a cycle later; the card still says what was switched, and when."""
    entry = await _setup(hass, shadow=False)
    async_mock_service(hass, "switch", "turn_on")
    decision = _entity(hass, f"{entry.entry_id}_last_decision")
    before = hass.states.get(decision).attributes
    assert before["last_action"] is None and before["last_time"] is None and before["last_load"] is None

    switched = dt_util.utcnow()
    await _cycle(hass, entry, export=1000)
    hass.states.async_set(POOL, "on")
    assert hass.states.get(decision).state == "turn_on"
    freezer.tick(timedelta(seconds=60))
    await _cycle(hass, entry, export=250)

    state = hass.states.get(decision)
    assert state.state == "none"
    attributes = state.attributes
    assert (attributes["last_action"], attributes["last_load"], attributes["last_reason"]) == ("turn_on", "Pool", "fits")
    assert attributes["last_shadow"] is False
    assert dt_util.parse_datetime(attributes["last_time"]) == switched

    # It survives a restart.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _cycle(hass, entry, export=250)
    attributes = hass.states.get(decision).attributes
    assert (attributes["last_action"], attributes["last_load"]) == ("turn_on", "Pool")
    assert dt_util.parse_datetime(attributes["last_time"]) == switched


def _keys(items: list[dict[str, Any]]) -> list[str]:
    return sorted({key for item in items for key in item})


async def test_the_demo_of_the_card_has_the_format_of_the_day_command(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_admin_user: MockUser,
    freezer: FrozenDateTimeFactory,
) -> None:
    """`frontend/demo/day-format.json` is what the command answers: the browser tests check the demo against it.

    Run with `UPDATE_DAY_FORMAT=1` to write the file again after changing the command.
    """
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=12))
    for entity in ("sensor.pv_power", "sensor.price"):
        hass.states.async_set(entity, "2000" if "pv" in entity else "0.2", {"unit_of_measurement": "W"})
    # With export control managed by SolarSplit, so every export entity is in the answer.
    hass.states.async_set("switch.export_limit", "off")
    entry = await _setup(
        hass, pool="on",
        loads=[
            _load("Pool", POOL, 750, 1, **{CONF_MIN_HOURS: 4, CONF_DEADLINE: "17:00"}),
            _load("Living room", AC, 900, 2, **{CONF_HVAC_MODE: "cool", CONF_ON_DEMAND: True}),
        ],
        **{
            CONF_PV_SENSOR: "sensor.pv_power", CONF_BUY_PRICE_SENSOR: "sensor.price",
            CONF_EXPORT_MODE: EXPORT_MODE_MANAGE, CONF_SELL_PRICE_SENSOR: "sensor.price",
            CONF_EXPORT_SWITCH: "switch.export_limit",
        },
    )
    for _ in range(3):
        freezer.tick(timedelta(seconds=60))
        await _cycle(hass, entry, export=500)

    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
    client = await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))
    await client.send_json_auto_id({"type": "solarsplit/day"})
    day = (await client.receive_json())["result"]
    await client.send_json_auto_id({"type": "solarsplit/entries"})
    entries = (await client.receive_json())["result"]

    assert day["entry_id"] == ENTRY_ID
    # Every entity the card is told about exists, and every load one is of a known kind.
    for entity_id in day["entities"].values():
        assert hass.states.get(entity_id) is not None, entity_id
    for load in day["managed_loads"]:
        assert set(load["entities"]) <= set(LOAD_ENTITIES)
        for entity_id in load["entities"].values():
            assert hass.states.get(entity_id) is not None, entity_id
    assert _keys(day["managed_loads"]) == ["entities", "id", "name"]

    found = {
        "day": sorted(day),
        "entities": sorted(day["entities"]),
        "load": _keys(day["managed_loads"]),
        "load_entities": sorted(LOAD_ENTITIES),
        "slot": _keys([slot for slot in day["slots"] if slot is not None]),
        "entry": _keys(entries),
    }
    if os.environ.get("UPDATE_DAY_FORMAT"):
        DAY_FORMAT.write_text(json.dumps(found, indent=2) + "\n")
    assert json.loads(DAY_FORMAT.read_text()) == found

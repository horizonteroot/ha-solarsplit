"""SolarSplit: share PV surplus among prioritised loads in Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HassJob, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr

from .const import DOMAIN, LABEL_NAME, LEGACY_LABEL_ID
from .coordinator import SolarSplitCoordinator
from .export_control import CAUSE_STOP, CAUSE_UNLOAD
from .frontend import async_register_frontend, async_unregister_frontend
from .settings import (
    DEFAULTS,
    LOAD_DEFAULTS,
    config_snapshot,
    get_settings,
    load_settings,
)
from .websocket import async_register as async_register_websocket

__all__ = ["DEFAULTS", "LOAD_DEFAULTS", "get_settings", "load_settings"]

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR, Platform.BUTTON, Platform.NUMBER, Platform.SELECT, Platform.SENSOR, Platform.SWITCH,
]

type SolarSplitConfigEntry = ConfigEntry[SolarSplitCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: SolarSplitConfigEntry) -> bool:
    """Set up SolarSplit from a config entry."""
    coordinator = SolarSplitCoordinator(hass, entry)
    await coordinator.async_load_memory()
    await coordinator.async_release_on_start()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_label_entities(hass, entry)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    async_register_websocket(hass)
    # The card comes with the integration: served and registered by itself.
    await async_register_frontend(hass)

    @callback
    def _save_on_stop(_: Event) -> None:
        # Written with Home Assistant's final write, whatever was saved before.
        coordinator.save_memory()
        coordinator.save_metrics()

    async def _release_on_stop(_: Event) -> None:
        # Only a fallback, for a stop whose shutdown jobs did not run: at this event it is
        # already late for an actuator that is an automation or a script.
        if not coordinator.stopping:
            coordinator.stopping = True
            await coordinator.async_release_export(CAUSE_STOP)
        coordinator.save_memory()

    # Nobody watches the inverter once Home Assistant is down: a limit SolarSplit set is
    # released before the stop event, while integrations, automations and scripts still work.
    entry.async_on_unload(hass.async_add_shutdown_job(HassJob(coordinator.async_release_before_stop)))
    entry.async_on_unload(hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, _save_on_stop))
    entry.async_on_unload(hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, _release_on_stop))
    await coordinator.coordination.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SolarSplitConfigEntry) -> bool:
    """Unload a config entry: give regulable loads their maximum back, release an export limit SolarSplit
    set, and save the loop's memory and the metrics.

    Nothing is published to a grid-feed load from here on: its own watchdog takes over.
    """
    await entry.runtime_data.coordination.async_stop()
    await entry.runtime_data.async_release_limits()
    await entry.runtime_data.async_release_export(CAUSE_UNLOAD)
    entry.runtime_data.clear_issues()
    await entry.runtime_data.async_save_memory()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: SolarSplitConfigEntry) -> None:
    """Delete the saved memory with the entry, and the card's resource with the last entry."""
    await SolarSplitCoordinator(hass, entry).async_remove_memory()
    if not hass.config_entries.async_entries(DOMAIN):
        await async_unregister_frontend(hass)


async def _async_reload(hass: HomeAssistant, entry: SolarSplitConfigEntry) -> None:
    """Reload when the options or the loads change, but not for changes applied on the fly."""
    if config_snapshot(entry) == entry.runtime_data.snapshot:
        return
    await hass.config_entries.async_reload(entry.entry_id)


@callback
def _async_label_entities(hass: HomeAssistant, entry: SolarSplitConfigEntry) -> None:
    """Give every entity of the entry the SolarSplit label, creating it if needed.

    The label is found by the label_id saved in the entry's memory, so a renamed label
    keeps being used. Without a saved one (a new installation, or 0.5.0 and earlier) the
    label created by earlier versions is adopted, if it exists, before creating a new one.
    """
    coordinator = entry.runtime_data
    labels = lr.async_get(hass)
    label = None
    for label_id in (coordinator.label_id, LEGACY_LABEL_ID):
        if label_id and (label := labels.async_get_label(label_id)):
            break
    if label is None:
        label = labels.async_get_label_by_name(LABEL_NAME) or labels.async_create(LABEL_NAME, icon="mdi:solar-power")
    if coordinator.label_id != label.label_id:
        coordinator.label_id = label.label_id
        coordinator.save_memory()
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if label.label_id not in entity.labels:
            registry.async_update_entity(entity.entity_id, labels=entity.labels | {label.label_id})

"""Buttons: acknowledge the safety stop of a relay load (docs/coordination-protocol.md)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SolarSplitConfigEntry
from .entity import SolarSplitEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: SolarSplitConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the acknowledge button to every load SolarSplit switches."""
    coordinator = entry.runtime_data
    for load in coordinator.loads:
        if load.switched:
            async_add_entities([AcknowledgeStopButton(coordinator, "acknowledge_stop", load)], config_subentry_id=load.id)


class AcknowledgeStopButton(SolarSplitEntity, ButtonEntity):
    """Ends the safety stop the integration that looks after the load asked for.

    Only the user presses it, once the cause is solved: the load is managed again.
    Without a safety stop in force it does nothing.
    """

    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        """Acknowledge the stop."""
        await self.coordinator.async_acknowledge_stop(self.load.id)

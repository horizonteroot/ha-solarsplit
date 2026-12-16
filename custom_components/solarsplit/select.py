"""Select: the manual control of the export limit SolarSplit manages (docs/export-control.md)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SolarSplitConfigEntry
from .const import EXPORT_MODE_MANAGE
from .entity import SolarSplitEntity
from .export_control import SELECTS


async def async_setup_entry(
    hass: HomeAssistant, entry: SolarSplitConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the export select, only when SolarSplit has an actuator to limit the export with."""
    coordinator = entry.runtime_data
    if coordinator.export_mode == EXPORT_MODE_MANAGE:
        async_add_entities([ExportSelect(coordinator, "export")])


class ExportSelect(SolarSplitEntity, SelectEntity):
    """Auto (SolarSplit decides), limited or free. Kept in the coordinator's memory, saved across restarts."""

    _attr_options = SELECTS

    @property
    def current_option(self) -> str:
        """The option chosen."""
        return self.coordinator.export_select

    async def async_select_option(self, option: str) -> None:
        """Choose, and run a cycle so the inverter follows at once."""
        self.coordinator.set_export_select(option)
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

"""The filter reset from the message under Settings > Repairs."""

from __future__ import annotations

from typing import Any

from homeassistant import data_entry_flow
from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.core import HomeAssistant

from .const import DOMAIN


class FilterResetFlow(RepairsFlow):
    """Reset the filter counter once the user has cleaned the filter."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Remember the unit the message is about."""
        self._data = data

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> data_entry_flow.FlowResult:
        """Start with the question."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> data_entry_flow.FlowResult:
        """Ask whether the filter is clean, then start the reset.

        The reset runs in the background and is checked against the status of
        the unit. If it did not take, the message comes back.
        """
        if user_input is None:
            return self.async_show_form(
                step_id="confirm",
                description_placeholders={"device": self._data["device"]},
            )
        hub = self.hass.data.get(DOMAIN, {}).get(self._data["entry_id"])
        device = hub.device(self._data["serial_number"]) if hub else None
        if device is None:
            return self.async_abort(reason="not_loaded")
        hub.async_start_filter_reset(device)
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Return the flow for a message."""
    if data and data.get("serial_number"):
        return FilterResetFlow(data)
    return ConfirmRepairFlow()

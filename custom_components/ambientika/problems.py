"""Problems that need the user, shown under Settings > Repairs.

A filter that has to be cleaned and, if chosen in the options, a unit without
contact and a cloud that does not answer. A message goes away by itself once the problem is gone. Every
change also fires the event ``ambientika_alert``, for notifications.

The idea, the event and the times come from Ambientika Plus by Andrea Saino
(https://github.com/trapassati/ambientika-plus, MIT licence).
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import CONF_MESSAGE_CLOUD, CONF_MESSAGE_OFFLINE, DOMAIN
from .logic import (
    PROBLEM_CLOUD,
    PROBLEM_FILTER,
    PROBLEM_OFFLINE,
    ProblemTracker,
    UnitReading,
)

if TYPE_CHECKING:
    from .hub import AmbientikaHub

EVENT_ALERT = "ambientika_alert"
# How the cloud says that it has no status of a unit.
NO_STATUS_PACKET = "status packet not found"

Problem = tuple[str, str | None]


class Problems:
    """The messages of one Ambientika account."""

    def __init__(self, hass: HomeAssistant, hub: AmbientikaHub) -> None:
        """Start without a message."""
        self._hass = hass
        self._hub = hub
        self._tracker = ProblemTracker()
        # problem -> name of the unit in the message
        self._shown: dict[Problem, str] = {}

    def _reading(self, device) -> UnitReading:
        hub, serial = self._hub, device.serial_number
        view = hub.view(serial)
        reason = str(hub.diagnostics(serial)["last_failure_reason"] or "")
        return UnitReading(
            serial=serial,
            answers=view is not None,
            not_reported=view is None and NO_STATUS_PACKET in reason.lower(),
            # The cloud cannot clear the counter of a Slave, so a message about
            # it could not be resolved. Its sensor Filter Status shows it.
            filter_bad=not hub.is_slave(device)
            and str((view or {}).get("filters_status")).lower() == "bad",
            resetting=hub.reset_state(serial) == "running",
        )

    @callback
    def async_update(self) -> None:
        """Bring the messages in line with the last readings."""
        names = {device.serial_number: device.name for device in self._hub.devices}
        wanted = self._tracker.update(
            [self._reading(device) for device in self._hub.devices], time.monotonic()
        )
        options = self._hub.options
        if not options[CONF_MESSAGE_OFFLINE]:
            wanted = {p for p in wanted if p[0] != PROBLEM_OFFLINE}
        if not options[CONF_MESSAGE_CLOUD]:
            wanted = {p for p in wanted if p[0] != PROBLEM_CLOUD}
        for problem in [p for p in self._shown if p not in wanted]:
            name = self._shown.pop(problem)
            ir.async_delete_issue(self._hass, DOMAIN, self._issue_id(problem))
            self._fire(problem, name, active=False)
        for problem in sorted(wanted, key=str):
            kind, serial = problem
            name = names.get(serial, "") if serial else ""
            # Also when it is shown already: "Submit" in the filter message
            # closes it, and it has to come back if the reset did not take.
            ir.async_create_issue(
                self._hass,
                DOMAIN,
                self._issue_id(problem),
                data={
                    "entry_id": self._hub.config_entry.entry_id,
                    "serial_number": serial,
                    "device": name,
                },
                is_fixable=kind == PROBLEM_FILTER,
                is_persistent=False,
                severity=ir.IssueSeverity.ERROR
                if kind == PROBLEM_CLOUD
                else ir.IssueSeverity.WARNING,
                translation_key=kind,
                translation_placeholders={"device": name},
            )
            if problem not in self._shown:
                self._fire(problem, name, active=True)
            self._shown[problem] = name

    @callback
    def async_clear(self) -> None:
        """Take the messages away when the integration is unloaded."""
        for problem in self._shown:
            ir.async_delete_issue(self._hass, DOMAIN, self._issue_id(problem))
        self._shown.clear()

    def _issue_id(self, problem: Problem) -> str:
        kind, serial = problem
        return f"{kind}_{serial or self._hub.config_entry.entry_id}"

    def _fire(self, problem: Problem, name: str, *, active: bool) -> None:
        kind, serial = problem
        self._hass.bus.async_fire(
            EVENT_ALERT,
            {
                "type": kind,
                "device": name or None,
                "serial_number": serial,
                "active": active,
                "entry_id": self._hub.config_entry.entry_id,
            },
        )

"""Problems that need the user, shown under Settings > Repairs.

A filter that has to be cleaned and, if chosen in the options, a unit without
contact and a cloud that does not answer. A message goes away by itself once the problem is gone. Every
change also fires the event ``ambientika_alert``, for notifications. A message
that is still open after a restart of Home Assistant or a reload of the
integration is shown again, but not announced a second time. An event that
comes up while Home Assistant is starting waits until automations listen.

The idea, the event and the times come from Ambientika Plus by Andrea Saino
(https://github.com/trapassati/ambientika-plus, MIT licence).
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import CoreState, HomeAssistant, callback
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
# entry ID -> the messages that were shown when the entry was unloaded
DATA_TOLD = f"{DOMAIN}_told"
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
        # False until the messages from before a restart or reload are taken over
        self._resumed = False
        # Events that are not fired yet, see _send
        self._waiting: list[dict[str, Any]] = []
        self._was_running = hass.state is CoreState.running

    def _resume(self, names: dict[str, str]) -> None:
        """Take over the messages the user already knows.

        Home Assistant keeps an issue over a restart until it is created again
        or deleted, and a reload leaves the messages in hass.data. They go on
        without a second event; one whose problem is gone meanwhile goes away
        with the event, like at any other time.
        """
        entry_id = self._hub.config_entry.entry_id
        known: dict[Problem, str] = dict(
            self._hass.data.get(DATA_TOLD, {}).pop(entry_id, {})
        )
        registry = ir.async_get(self._hass)
        candidates: list[Problem] = [(PROBLEM_CLOUD, None)]
        for serial in names:
            candidates += [(PROBLEM_FILTER, serial), (PROBLEM_OFFLINE, serial)]
        for problem in candidates:
            if registry.async_get_issue(DOMAIN, self._issue_id(problem)) is not None:
                known.setdefault(problem, names.get(problem[1] or "", ""))
        self._shown = known
        self._tracker = ProblemTracker(known)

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
        if not self._resumed:
            self._resumed = True
            self._resume(names)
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
        self._send()

    @callback
    def async_clear(self) -> None:
        """Take the messages away when the integration is unloaded.

        They are remembered, so that a reload does not announce them again.
        """
        if self._resumed:
            self._hass.data.setdefault(DATA_TOLD, {})[
                self._hub.config_entry.entry_id
            ] = dict(self._shown)
        # What still waits goes out now, unless Home Assistant is not running.
        self._was_running = self._hass.state is CoreState.running
        self._send()
        for problem in self._shown:
            ir.async_delete_issue(self._hass, DOMAIN, self._issue_id(problem))
        self._shown.clear()

    def _issue_id(self, problem: Problem) -> str:
        kind, serial = problem
        return f"{kind}_{serial or self._hub.config_entry.entry_id}"

    def _fire(self, problem: Problem, name: str, *, active: bool) -> None:
        kind, serial = problem
        self._waiting.append(
            {
                "type": kind,
                "device": name or None,
                "serial_number": serial,
                "active": active,
                "entry_id": self._hub.config_entry.entry_id,
            }
        )

    def _send(self) -> None:
        """Fire the events that wait.

        Automations attach their triggers only when Home Assistant has started,
        so an event fired while it starts would be lost for them. Such an event
        waits until Home Assistant was already running at the update before,
        that is for one to two readings after the start. Later nothing waits.
        """
        if self._was_running:
            for data in self._waiting:
                self._hass.bus.async_fire(EVENT_ALERT, data)
            self._waiting.clear()
        self._was_running = self._hass.state is CoreState.running

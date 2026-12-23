"""Tests for the firmware versions and for the problems shown under Repairs.

These tests run with nothing but pytest: ``python -m pytest tests``.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "ambientika"
_spec = importlib.util.spec_from_file_location(
    "ambientika_logic_problems", COMPONENT / "logic.py"
)
logic = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = logic
_spec.loader.exec_module(logic)

Unit = logic.UnitReading
OK = Unit("A", answers=True)
OTHER = Unit("B", answers=True)
GONE = Unit("A", answers=False, not_reported=True)
FAILED_A = Unit("A", answers=False)
FAILED_B = Unit("B", answers=False)
DIRTY = Unit("A", answers=True, filter_bad=True)
OFFLINE = {("offline", "A")}
FILTER = {("filter", "A")}
CLOUD = ("cloud", None)


def test_firmware_from_either_answer() -> None:
    """The versions are found in the list of houses and in a room of a house."""
    houses = [
        {
            "houseId": 1,
            "zones": [{"devices": [{"serialNumber": "A", "radioFwVersion": "0.0.27"}]}],
        }
    ]
    house = {
        "rooms": [
            {
                "devices": [
                    {
                        "serialNumber": "A",
                        "microFwVersion": "0.1.19",
                        "radioFwVersion": None,
                    },
                    {"serialNumber": "B", "microFwVersion": ""},
                ]
            }
        ]
    }
    assert logic.find_firmware(houses, house) == {
        "A": {"controller": "0.1.19", "radio": "0.0.27"}
    }


def test_firmware_without_versions_or_with_odd_answers() -> None:
    """Whatever the cloud sends, the search never fails."""
    assert logic.find_firmware() == {}
    assert logic.find_firmware(None, "x", 3, [None, {"serialNumber": 5}]) == {}


def test_unit_without_contact_after_30_minutes() -> None:
    """The message comes after 30 minutes and goes with the next status."""
    tracker = logic.ProblemTracker()
    assert tracker.update([GONE, OTHER], 0) == set()
    assert tracker.update([GONE, OTHER], 1799) == set()
    assert tracker.update([GONE, OTHER], 1800) == OFFLINE
    assert tracker.update([OK, OTHER], 1830) == set()
    assert tracker.update([GONE, OTHER], 1860) == set()


def test_single_unit_without_contact_is_not_a_cloud_failure() -> None:
    """The cloud answers that it has no status: the unit is away, not the cloud."""
    tracker = logic.ProblemTracker()
    tracker.update([GONE], 0)
    assert tracker.update([GONE], 5000) == OFFLINE


def test_cloud_after_15_minutes_and_unit_problems_stay() -> None:
    """Without the cloud the units are not reported as offline one by one."""
    tracker = logic.ProblemTracker()
    assert tracker.update([DIRTY, OTHER], 0) == FILTER
    assert tracker.update([FAILED_A, FAILED_B], 30) == FILTER
    assert tracker.update([FAILED_A, FAILED_B], 930) == FILTER | {CLOUD}
    assert tracker.update([FAILED_A, FAILED_B], 9000) == FILTER | {CLOUD}
    assert tracker.update([DIRTY, OTHER], 9030) == FILTER


def test_filter_message_during_and_after_a_reset() -> None:
    """It pauses while the reset runs and returns if the reset did not take."""
    tracker = logic.ProblemTracker()
    running = Unit("A", answers=True, filter_bad=True, resetting=True)
    assert tracker.update([DIRTY], 0) == FILTER
    assert tracker.update([running], 30) == set()
    assert tracker.update([DIRTY], 60) == FILTER
    assert tracker.update([OK], 90) == set()


def test_filter_of_a_slave_and_of_a_unit_that_goes_away() -> None:
    """A Slave gets its own text; a unit that goes away keeps its filter message."""
    tracker = logic.ProblemTracker()
    slave = Unit("A", answers=True, filter_bad=True, filter_stuck=True)
    assert tracker.update([slave, OTHER], 0) == {("filter_slave", "A")}
    assert tracker.update([DIRTY, OTHER], 30) == FILTER
    assert tracker.update([GONE, OTHER], 60) == FILTER
    assert tracker.update([GONE, OTHER], 1860) == FILTER | OFFLINE


def test_no_units() -> None:
    """An account without units has no problems."""
    assert logic.ProblemTracker().update([], 99999) == set()

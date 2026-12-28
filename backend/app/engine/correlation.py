"""Decide whether a Wazuh alert belongs to an exercise.

The rules are fixed and explainable. An alert is never related only because it arrived during the
exercise: it must also name something the exercise used, or come from a rule the scenario expects.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal

from app.schemas.alerts import Alert

Confidence = Literal["high", "medium", "low"]
Reason = Literal["same_endpoint", "in_time_window", "names_activity", "rule_fits"]

# Allows for rounded timestamps. Larger clock differences must be fixed on the computers.
CLOCK_TOLERANCE = timedelta(seconds=2)
# Where Wazuh 4.x puts account names and file paths.
_FIELDS = ("full_log", "previous_output", "data.srcuser", "data.dstuser", "syscheck.path")


@dataclass(frozen=True)
class Activity:
    """One executed action and the exact texts that identify it, such as an account name."""

    started_at: datetime
    indicators: tuple[str, ...]


@dataclass(frozen=True)
class Expectation:
    agent_id: str
    start: datetime
    end: datetime
    rule_ids: frozenset[str]
    activities: Sequence[Activity]


@dataclass(frozen=True)
class Match:
    confidence: Confidence
    reasons: tuple[Reason, ...]


def correlate(alert: Alert, source: dict[str, Any], expected: Expectation) -> Match | None:
    if alert.agent.id != expected.agent_id or alert.timestamp is None:
        return None
    if not expected.start - CLOCK_TOLERANCE <= alert.timestamp < expected.end:
        return None

    texts = [text for name in _FIELDS if isinstance(text := _field(source, name), str)]
    names_activity = any(
        alert.timestamp >= activity.started_at - CLOCK_TOLERANCE
        and any(_contains(text, indicator) for text in texts for indicator in activity.indicators)
        for activity in expected.activities
    )
    rule_fits = alert.rule.id in expected.rule_ids

    base: tuple[Reason, ...] = ("same_endpoint", "in_time_window")
    if names_activity and rule_fits:
        return Match("high", (*base, "names_activity", "rule_fits"))
    if names_activity:
        return Match("medium", (*base, "names_activity"))
    if rule_fits:
        return Match("low", (*base, "rule_fits"))
    return None


def _contains(text: str, indicator: str) -> bool:
    """Whole names only: "training-a" must not match "training-admin" or "training-a.old"."""
    pattern = rf"(?<![\w-])(?<![\w-]\.){re.escape(indicator)}(?!\.?[\w-])"
    return re.search(pattern, text) is not None


def _field(source: dict[str, Any], name: str) -> Any:
    value: Any = source
    for part in name.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value

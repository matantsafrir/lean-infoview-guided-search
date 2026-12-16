"""Versioned, reproducible annotations derived from Lean output."""

from __future__ import annotations

from typing import Any


STATUS_CLASSIFIER = "diagnostic_status_v1"
ACTIVE_GOAL_CLASSIFIER = "lean_target_active_goals_v1"
GOAL_COUNT_CLASSIFIER = "lean_target_goal_count_v1"


def derive_active_goal_label(target: str) -> bool:
    """Return Lean's goal-presence label from a normalized training target."""
    if target.startswith("<NO_GOALS>"):
        return False
    if target.startswith("<GOALS>"):
        return True
    raise ValueError("Training target does not begin with <GOALS> or <NO_GOALS>")


def derive_goal_count(target: str) -> int:
    """Count focused goals from a normalized model-facing Lean target."""
    if target.startswith("<NO_GOALS>"):
        return 0
    if not target.startswith("<GOALS>"):
        raise ValueError("Training target does not begin with <GOALS> or <NO_GOALS>")
    closing = target.find("</GOALS>")
    if closing < 0:
        raise ValueError("Training target has no closing </GOALS> tag")
    count = target[:closing].count("<GOAL>")
    if count <= 0:
        raise ValueError("A <GOALS> target contains no <GOAL> blocks")
    return count


def derive_annotations(lean_output: dict[str, Any]) -> dict[str, Any]:
    """Derive sampling metadata without changing the model-facing Lean output."""
    goals = lean_output["goals"]
    diagnostics = lean_output["diagnostics"]
    errors = [
        diagnostic
        for diagnostic in diagnostics
        if diagnostic["severity"] == "error"
    ]
    if any(
        not diagnostic["message"].startswith("unsolved goals")
        for diagnostic in errors
    ):
        status = "error"
    elif errors:
        status = "incomplete"
    elif goals:
        status = "open"
    else:
        status = "complete"

    return {
        "source": "derived",
        "classifier": STATUS_CLASSIFIER,
        "status": status,
        "goal_count": len(goals),
        "error_diagnostic_count": len(errors),
    }

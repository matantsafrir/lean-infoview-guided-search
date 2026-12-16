"""Whitelist canonical fields into a minimal model-facing training view."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from infoview_data.cursorize import DEFAULT_FIXTURE_RECORDS
from infoview_data.validation import (
    validate_canonical_records,
    validate_training_records,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIXTURE_TRAINING = (
    PROJECT_ROOT / "data" / "processed" / "fixtures" / "training.jsonl"
)

MISSING_END_MARKER = "set_option linter.style.missingEnd false"
EOF_WHITESPACE_MARKER = "set_option linter.style.whitespace false"


def normalize_training_diagnostic(diagnostic: dict[str, str]) -> str:
    """Shorten known truncation-linter warnings in the model-facing target."""
    message = diagnostic["message"]
    if diagnostic["severity"] == "warning":
        if MISSING_END_MARKER in message:
            return "<MISSING_END>"
        if EOF_WHITESPACE_MARKER in message:
            return "<EOF_WHITESPACE>"
    return message


def _render_goal(goal: dict[str, Any]) -> str:
    lines = []
    if goal["user_name"]:
        lines.append(f"case {goal['user_name']}")
    for hypothesis in goal["hypotheses"]:
        names = " ".join(hypothesis["names"])
        if hypothesis["value"] is None:
            lines.append(f"{names} : {hypothesis['type']}")
        else:
            lines.append(
                f"{names} : {hypothesis['type']} := {hypothesis['value']}"
            )
    lines.append(f"{goal['goal_prefix']}{goal['target']}")
    return "\n".join(lines)


def render_training_target(lean_output: dict[str, Any]) -> str:
    """Render only Lean-supplied goals and diagnostics into the target format."""
    goals = lean_output["goals"]
    diagnostics = lean_output["diagnostics"]
    if goals:
        rendered = ["<GOALS>"]
        for goal in goals:
            rendered.extend(("<GOAL>", _render_goal(goal), "</GOAL>"))
        rendered.append("</GOALS>")
    else:
        rendered = ["<NO_GOALS>"]

    if diagnostics:
        rendered.append("<DIAGNOSTICS>")
        for diagnostic in diagnostics:
            rendered.extend(
                (
                    f'<DIAGNOSTIC severity="{diagnostic["severity"]}">',
                    normalize_training_diagnostic(diagnostic),
                    "</DIAGNOSTIC>",
                )
            )
        rendered.append("</DIAGNOSTICS>")
    else:
        rendered.append("<NO_DIAGNOSTICS>")
    return "\n".join(rendered)


def to_training_record(canonical: dict[str, Any]) -> dict[str, str]:
    """Create the complete model-facing record using an explicit whitelist."""
    return {
        "input": canonical["input"].get("context", "")
        + canonical["input"]["prefix"],
        "target": render_training_target(canonical["lean_output"]),
    }


def build_training_records(
    canonical_file: Path = DEFAULT_FIXTURE_RECORDS,
    output_file: Path = DEFAULT_FIXTURE_TRAINING,
) -> int:
    """Export canonical records to annotation-free training JSONL."""
    canonical_records = []
    with canonical_file.expanduser().resolve().open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                canonical_records.append(json.loads(line))
    validate_canonical_records(canonical_records)
    training_records = [to_training_record(record) for record in canonical_records]
    validate_training_records(training_records)

    destination = output_file.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as stream:
        for record in training_records:
            json.dump(record, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
    return len(training_records)

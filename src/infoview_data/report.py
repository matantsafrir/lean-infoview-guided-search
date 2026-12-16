"""Render human-readable walkthroughs of canonical prefix records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from infoview_data.extract import PROJECT_ROOT
from infoview_data.mathlib_pilot import DEFAULT_MATHLIB_PILOT_RECORDS
from infoview_data.training import to_training_record


DEFAULT_WALKTHROUGH_THEOREM = "subset_iff_notMem"
DEFAULT_WALKTHROUGH_OUTPUT = (
    PROJECT_ROOT
    / "reports"
    / "mathlib_pilot"
    / "subset_iff_notMem_walkthrough.md"
)


def render_theorem_walkthrough(
    records: list[dict[str, Any]], theorem_name: str
) -> str:
    """Render every model input/target pair for one theorem as Markdown."""
    selected = sorted(
        (
            record
            for record in records
            if record["declaration"]["name"] == theorem_name
        ),
        key=lambda record: record["cursor"]["index"],
    )
    if not selected:
        raise ValueError(f"No canonical records found for theorem {theorem_name!r}")
    contexts = {record["input"].get("context", "") for record in selected}
    if len(contexts) != 1:
        raise ValueError(f"The context changes within theorem {theorem_name!r}")

    original_theorem = selected[-1]["input"]["prefix"]
    lines = [
        f"# Prefix walkthrough: `{theorem_name}`",
        "",
        "This document displays every token-boundary sample and the final ",
        "declaration-completion sample generated for one ",
        "Mathlib theorem. Each input block is the exact model-facing input and ",
        "ends exactly where the cursor was placed. Each output block is the ",
        "normalized training target produced from Lean's Infoview response.",
        "",
        "## Original theorem",
        "",
        "```lean",
        original_theorem,
        "```",
        "",
    ]

    for record in selected:
        training_record = to_training_record(record)
        index = record["cursor"]["index"]
        token = record["cursor"]["token_text"]
        cursor_label = (
            f"after `{token}`"
            if record["cursor"].get("kind", "token") == "token"
            else "after the completed declaration"
        )
        lines.extend(
            (
                f"## Cursor {index}: {cursor_label}",
                "",
                "### Truncated input",
                "",
                "```lean",
                training_record["input"],
                "```",
                "",
                "### Normalized Infoview snapshot",
                "",
                "```text",
                training_record["target"],
                "```",
                "",
            )
        )
    return "\n".join(lines)


def build_theorem_walkthrough(
    canonical_file: Path = DEFAULT_MATHLIB_PILOT_RECORDS,
    output_file: Path = DEFAULT_WALKTHROUGH_OUTPUT,
    theorem_name: str = DEFAULT_WALKTHROUGH_THEOREM,
) -> int:
    """Read canonical JSONL and write one theorem's Markdown walkthrough."""
    records = []
    with canonical_file.expanduser().resolve().open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                records.append(json.loads(line))
    rendered = render_theorem_walkthrough(records, theorem_name)
    destination = output_file.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(rendered, encoding="utf-8")
    return sum(
        record["declaration"]["name"] == theorem_name for record in records
    )

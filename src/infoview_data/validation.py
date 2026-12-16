"""Structural validation for canonical and model-facing dataset records."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from infoview_data.annotations import STATUS_CLASSIFIER, derive_annotations
from infoview_data.schema import SCHEMA_VERSION


CANONICAL_KEYS = {
    "schema_version",
    "id",
    "declaration",
    "variant",
    "provenance",
    "cursor",
    "input",
    "lean_output",
    "annotations",
}
LEAN_OUTPUT_KEYS = {"goals", "diagnostics"}
LEAN_GOAL_KEYS = {"hypotheses", "target", "user_name", "goal_prefix"}
LEAN_HYPOTHESIS_KEYS = {"names", "type", "value"}
LEAN_DIAGNOSTIC_KEYS = {"severity", "message"}
ANNOTATION_KEYS = {
    "source",
    "classifier",
    "status",
    "goal_count",
    "error_diagnostic_count",
}


def validate_canonical_records(records: list[dict[str, Any]]) -> None:
    """Reject malformed records or accidental mixing of Lean and derived data."""
    seen_ids = set()
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        if set(record) != CANONICAL_KEYS:
            raise ValueError(f"Unexpected canonical fields: {set(record) ^ CANONICAL_KEYS}")
        if record["schema_version"] != SCHEMA_VERSION:
            raise ValueError(f"Unexpected schema version: {record['schema_version']}")
        if record["id"] in seen_ids:
            raise ValueError(f"Duplicate record id: {record['id']}")
        seen_ids.add(record["id"])

        input_keys = set(record["input"])
        if input_keys not in ({"prefix"}, {"context", "prefix"}):
            raise ValueError(
                "Canonical input must contain a prefix and optional source context"
            )
        if "context" in record["input"] and not isinstance(
            record["input"]["context"], str
        ):
            raise ValueError("Canonical source context must be a string")
        lean_output = record["lean_output"]
        if set(lean_output) != LEAN_OUTPUT_KEYS:
            raise ValueError("lean_output may contain only goals and diagnostics")
        for goal in lean_output["goals"]:
            if set(goal) != LEAN_GOAL_KEYS:
                raise ValueError(f"Unexpected Lean goal fields: {set(goal)}")
            for hypothesis in goal["hypotheses"]:
                if set(hypothesis) != LEAN_HYPOTHESIS_KEYS:
                    raise ValueError(
                        f"Unexpected Lean hypothesis fields: {set(hypothesis)}"
                    )
        for diagnostic in lean_output["diagnostics"]:
            if set(diagnostic) != LEAN_DIAGNOSTIC_KEYS:
                raise ValueError(f"Unexpected Lean diagnostic fields: {set(diagnostic)}")

        annotations = record["annotations"]
        if set(annotations) != ANNOTATION_KEYS:
            raise ValueError(f"Unexpected annotation fields: {set(annotations)}")
        if annotations["source"] != "derived":
            raise ValueError("Annotations must be explicitly marked as derived")
        if annotations["classifier"] != STATUS_CLASSIFIER:
            raise ValueError("Unknown annotation classifier")
        if annotations != derive_annotations(lean_output):
            raise ValueError("Derived annotations do not match Lean output")

        prefix = record["input"]["prefix"]
        cursor = record["cursor"]
        cursor_kind = cursor.get("kind", "token")
        if cursor_kind == "token":
            if not isinstance(cursor["token_text"], str) or not prefix.endswith(
                cursor["token_text"]
            ):
                raise ValueError("Prefix does not end at its recorded token")
            if cursor["token_end_byte"] <= cursor["token_start_byte"]:
                raise ValueError("Token ranges must have positive width")
        elif cursor_kind == "completion":
            if any(
                cursor[field] is not None
                for field in ("token_text", "token_start_byte", "token_end_byte")
            ):
                raise ValueError("A completion cursor cannot claim a Lean token")
            if not prefix or not prefix[-1].isspace():
                raise ValueError("A completion cursor must follow source whitespace")
            if record["variant"]["kind"] != "base_completion":
                raise ValueError("A completion cursor needs a completion variant")
            if annotations["goal_count"] != 0:
                raise ValueError("A completed declaration still has focused goals")
            if annotations["error_diagnostic_count"] != 0:
                raise ValueError("A completed declaration still has a Lean error")
        else:
            raise ValueError(f"Unknown cursor kind: {cursor_kind!r}")
        if cursor["declaration_character_offset"] != len(prefix):
            raise ValueError("Character offset does not match prefix length")
        groups[record["declaration"]["id"]].append(record)

    for group in groups.values():
        indices = [record["cursor"]["index"] for record in group]
        if indices != list(range(len(group))):
            raise ValueError("Cursor indices are not sequential")
        lengths = [len(record["input"]["prefix"]) for record in group]
        if any(left >= right for left, right in zip(lengths, lengths[1:])):
            raise ValueError("Declaration prefixes are not strictly increasing")


def validate_training_records(records: list[dict[str, str]]) -> None:
    """Ensure model-facing records expose only the two whitelisted strings."""
    for record in records:
        if set(record) != {"input", "target"}:
            raise ValueError("Training records may contain only input and target")
        if not isinstance(record["input"], str) or not isinstance(record["target"], str):
            raise ValueError("Training input and target must both be strings")

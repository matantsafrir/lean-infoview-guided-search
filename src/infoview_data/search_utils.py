"""Shared utilities for deterministic Lean proof-search experiments."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from infoview_data.extract import PROJECT_ROOT


def canonical_hash(value: Any) -> str:
    """Hash a JSON-compatible value using a deterministic encoding."""
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def source_prefix_bytes(checkpoint: dict[str, Any]) -> bytes:
    """Recover and verify the exact Lean source prefix for a checkpoint."""
    source_path = (PROJECT_ROOT / checkpoint["source"]["file"]).resolve()
    if not source_path.is_file():
        raise ValueError(f"Missing original Lean source: {source_path}")
    source_bytes = source_path.read_bytes()
    source_sha256 = hashlib.sha256(source_bytes).hexdigest()
    if source_sha256 != checkpoint["source"]["sha256"]:
        raise ValueError(f"Lean source changed since checkpoint selection: {source_path}")

    construction = checkpoint["source"].get("prefix_construction")
    if construction is None:
        prefix = source_bytes[: checkpoint["cursor"]["file_byte_offset"]]
    else:
        base_offset = construction["base_prefix_byte_offset"]
        if not 0 <= base_offset <= len(source_bytes):
            raise ValueError(
                f"Synthetic prefix offset is outside the source for "
                f"{checkpoint['checkpoint_id']}"
            )
        base = source_bytes[:base_offset]
        if hashlib.sha256(base).hexdigest() != construction["base_prefix_sha256"]:
            raise ValueError(
                f"Synthetic prefix base changed for {checkpoint['checkpoint_id']}"
            )
        prefix = base + construction["synthetic_suffix"].encode("utf-8")

    if hashlib.sha256(prefix).hexdigest() != checkpoint["source"]["prefix_sha256"]:
        raise ValueError(f"Lean source prefix changed for {checkpoint['checkpoint_id']}")
    return prefix


def continuation_separator(checkpoint: dict[str, Any], accepted_steps: int) -> str:
    """Return the whitespace inserted before the next generated tactic."""
    first = checkpoint["source"]["continuation_separator"]
    if accepted_steps == 0:
        return first
    if "\n" in first:
        indentation = first.rsplit("\n", 1)[1]
        if not indentation or indentation.strip():
            indentation = "  "
    else:
        indentation = "  "
    return "\n" + indentation

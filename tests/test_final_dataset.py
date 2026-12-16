"""Tests for the final positive-plus-ReProver model export."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from infoview_data.final_dataset import (
    _OutputWriters,
    _verify_attempt_hashes,
    positive_training_payload,
    reprover_training_payload,
)


def _lean_output(*, goals: bool = True) -> dict:
    return {
        "goals": (
            [
                {
                    "hypotheses": [],
                    "target": "True",
                    "user_name": None,
                    "goal_prefix": "⊢ ",
                }
            ]
            if goals
            else []
        ),
        "diagnostics": [],
    }


def _base_record() -> dict:
    return {
        "id": "source-1",
        "variant": {"parent_id": "parent-1"},
        "input": {
            "context": "import Mathlib\n\n",
            "prefix": "theorem demo : True := by",
        },
        "lean_output": _lean_output(),
    }


def _reprover_records() -> tuple[dict, dict, dict]:
    checkpoint = {
        "checkpoint_id": "checkpoint-1",
        "source_record_id": "source-1",
        "parent_id": "parent-1",
        "source": {"continuation_separator": "\n  "},
    }
    proposal = {
        "checkpoint_id": "checkpoint-1",
        "proposal_id": "proposal-1",
        "tactic": "exact True.intro",
    }
    result = {
        "proposal_id": "proposal-1",
        "system_error": None,
        "lean_output": _lean_output(goals=False),
    }
    return checkpoint, proposal, result


def test_positive_payload_has_only_model_fields() -> None:
    payload = positive_training_payload(_base_record())

    assert payload == {
        "input": "import Mathlib\n\ntheorem demo : True := by",
        "target": "<GOALS>\n<GOAL>\n⊢ True\n</GOAL>\n</GOALS>\n<NO_DIAGNOSTICS>",
    }


def test_reprover_payload_appends_tactic_and_uses_saved_lean_output() -> None:
    checkpoint, proposal, result = _reprover_records()
    payload = reprover_training_payload(
        _base_record(), checkpoint, proposal, result
    )

    assert set(payload) == {"input", "target"}
    assert payload["input"].endswith("by\n  exact True.intro")
    assert payload["target"] == "<NO_GOALS>\n<NO_DIAGNOSTICS>"
    assert "proposal-1" not in json.dumps(payload)


def test_reprover_system_failure_cannot_reach_model_file() -> None:
    checkpoint, proposal, result = _reprover_records()
    result["system_error"] = "worker failed"
    result["lean_output"] = None

    with pytest.raises(ValueError, match="system failure"):
        reprover_training_payload(_base_record(), checkpoint, proposal, result)


def test_model_and_analysis_files_are_physically_separate(tmp_path: Path) -> None:
    payload = {"input": "by", "target": "<NO_GOALS>"}
    index = {
        "example_id": "example-1",
        "source_kind": "reprover",
        "analysis_category": "accepted_closed_goal",
    }
    with _OutputWriters(tmp_path / "model", tmp_path / "index") as writers:
        writers.write("train", payload, index)

    model_record = json.loads((tmp_path / "model" / "train.jsonl").read_text())
    index_record = json.loads(
        (tmp_path / "index" / "train.index.jsonl").read_text()
    )
    assert model_record == payload
    assert "analysis_category" not in model_record
    assert index_record == index


def test_attempt_hash_verification_reconstructs_exact_evaluated_code(
    tmp_path: Path,
) -> None:
    source = b"theorem demo : True := by\n  exact True.intro\n"
    cursor = source.index(b"exact")
    source_file = tmp_path / "Demo.lean"
    source_file.write_bytes(source)
    prefix = source[:cursor]
    separator = ""
    tactic = "exact True.intro"
    attempted = prefix + separator.encode() + tactic.encode()
    checkpoint = {
        "checkpoint_id": "checkpoint-1",
        "cursor": {"file_byte_offset": cursor},
        "source": {
            "file": str(source_file),
            "sha256": hashlib.sha256(source).hexdigest(),
            "prefix_sha256": hashlib.sha256(prefix).hexdigest(),
            "continuation_separator": separator,
        },
    }
    proposal = {
        "checkpoint_id": "checkpoint-1",
        "proposal_id": "proposal-1",
        "tactic": tactic,
    }
    result = {
        "proposal_id": "proposal-1",
        "attempted_source_sha256": hashlib.sha256(attempted).hexdigest(),
    }

    _verify_attempt_hashes([checkpoint], [proposal], [result])
    result["attempted_source_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Attempt hash mismatch"):
        _verify_attempt_hashes([checkpoint], [proposal], [result])

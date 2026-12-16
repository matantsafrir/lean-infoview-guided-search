"""Tests for the clean, same-path ReProver transition pilot."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from infoview_data.transition_pilot import (
    combine_reprover_transition_proposals,
    evaluate_reprover_transitions,
    prepare_reprover_transition_pilot,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )


def _goal(target: str = "True") -> dict:
    return {
        "goal_prefix": "⊢ ",
        "hypotheses": [],
        "target": target,
        "user_name": None,
    }


def _checkpoint(
    index: int,
    source_file: Path,
    *,
    split: str = "train",
    token_text: str = "by",
) -> dict:
    source = f"theorem demo{index} : True := by".encode()
    source_file.write_bytes(source)
    return {
        "checkpoint_id": f"checkpoint-{index}",
        "parent_id": f"parent-{index}",
        "split": split,
        "area": "logic",
        "phase": "start",
        "declaration": {"name": f"demo{index}", "module": "Demo"},
        "cursor": {
            "file_byte_offset": len(source),
            "token_text": token_text,
        },
        "source": {
            "file": str(source_file),
            "sha256": hashlib.sha256(source).hexdigest(),
            "prefix_sha256": hashlib.sha256(source).hexdigest(),
            "declaration_start_byte": 0,
            "continuation_separator": "\n  ",
        },
        "model_input": "⊢ True",
        "original_lean_output": {
            "goals": [_goal()],
            "diagnostics": [
                {"severity": "error", "message": "unsolved goals\n⊢ True"}
            ],
        },
    }


def _proposal(checkpoint: dict, index: int, tactic: str, source: str) -> dict:
    return {
        "proposal_id": f"proposal-{source}-{index}",
        "checkpoint_id": checkpoint["checkpoint_id"],
        "parent_id": checkpoint["parent_id"],
        "rank": index + 1,
        "raw_tactic": tactic,
        "tactic": tactic,
        "duplicate_within_checkpoint": False,
        "candidate_source": source,
        "model": {"name": "fake", "generation": {"method": source}},
    }


def test_prepare_selects_only_unambiguous_post_by_checkpoints(tmp_path: Path) -> None:
    source = tmp_path / "source"
    clean = _checkpoint(0, tmp_path / "Clean.lean", split="validation")
    inline = _checkpoint(1, tmp_path / "Inline.lean", token_text="simp")
    _write_jsonl(source / "checkpoints.jsonl", [clean, inline])
    _write_jsonl(
        source / "proposals.jsonl",
        [
            _proposal(clean, 0, "simp", "beam"),
            _proposal(inline, 1, "rfl", "beam"),
        ],
    )

    summary = prepare_reprover_transition_pilot(source, tmp_path / "pilot")

    assert summary["counts"]["checkpoints"] == 1
    assert summary["counts"]["beam_proposals"] == 1
    assert summary["counts"]["splits"]["validation"] == {
        "checkpoints": 1,
        "parents": 1,
    }
    assert len((tmp_path / "pilot" / "checkpoints.jsonl").read_text().splitlines()) == 1


def test_combine_removes_exact_tactic_duplicates_per_checkpoint(tmp_path: Path) -> None:
    checkpoint = _checkpoint(0, tmp_path / "Demo.lean")
    checkpoints = tmp_path / "checkpoints.jsonl"
    first = tmp_path / "beam.jsonl"
    second = tmp_path / "sample.jsonl"
    _write_jsonl(checkpoints, [checkpoint])
    _write_jsonl(first, [_proposal(checkpoint, 0, "simp", "beam")])
    _write_jsonl(
        second,
        [
            _proposal(checkpoint, 1, "simp", "sample"),
            _proposal(checkpoint, 2, "rfl", "sample"),
        ],
    )

    summary = combine_reprover_transition_proposals(
        checkpoints,
        [first, second],
        tmp_path / "combined.jsonl",
        tmp_path / "summary.json",
    )

    assert summary["counts"]["input_proposals"] == 3
    assert summary["counts"]["retained_proposals"] == 2
    assert summary["counts"]["removed_exact_tactic_duplicates"] == 1


def test_same_path_evaluation_derives_all_four_outcomes(tmp_path: Path) -> None:
    checkpoint = _checkpoint(0, tmp_path / "Demo.lean")
    tactics = ["bad", "skip", "change", "close"]
    proposals = [
        _proposal(checkpoint, index, tactic, "test")
        for index, tactic in enumerate(tactics)
    ]
    checkpoints_file = tmp_path / "checkpoints.jsonl"
    proposals_file = tmp_path / "proposals.jsonl"
    _write_jsonl(checkpoints_file, [checkpoint])
    _write_jsonl(proposals_file, proposals)

    before = checkpoint["original_lean_output"]
    after = {
        "bad": {
            "goals": [_goal()],
            "diagnostics": [
                {"severity": "error", "message": "tactic 'bad' failed"}
            ],
        },
        "skip": before,
        "change": {
            "goals": [_goal("False")],
            "diagnostics": [
                {"severity": "error", "message": "unsolved goals\n⊢ False"}
            ],
        },
        "close": {"goals": [], "diagnostics": []},
    }

    def fake_evaluator(attempts: list[dict], batch_size: int):
        assert batch_size == 7
        assert all(attempt["_prefix_cursor"] < len(attempt["_source_bytes"]) for attempt in attempts)
        return [
            {
                "before_lean_output": before,
                "after_lean_output": after[attempt["tactic"]],
                "system_error": None,
            }
            for attempt in attempts
        ]

    summary = evaluate_reprover_transitions(
        checkpoints_file,
        proposals_file,
        tmp_path / "results.jsonl",
        tmp_path / "summary.json",
        tmp_path / "report.md",
        lean_batch_size=7,
        evaluator=fake_evaluator,
    )

    assert summary["counts"]["labels"] == {
        "changed_open": 1,
        "closed": 1,
        "error": 1,
        "unchanged": 1,
    }
    results = [
        json.loads(line)
        for line in (tmp_path / "results.jsonl").read_text().splitlines()
    ]
    assert [result["outcome"]["outcome_label"] for result in results] == [
        "error",
        "unchanged",
        "changed_open",
        "closed",
    ]
    assert "same extraction path" in (tmp_path / "report.md").read_text()


def test_validated_later_original_boundary_saves_exact_code_and_states(
    tmp_path: Path,
) -> None:
    checkpoint = _checkpoint(0, tmp_path / "Demo.lean", token_text="h")
    checkpoint["transition_boundary"] = {
        "validated": True,
        "method": "original_mathlib_complete_tactic_boundary_v1",
        "after_by": False,
    }
    checkpoint["initial_code"] = (
        "import Mathlib\n\ntheorem demo : True := by\n  skip"
    )
    checkpoint["initial_state"] = (
        "<GOALS>\n<GOAL>\n⊢ True\n</GOAL>\n</GOALS>\n<NO_DIAGNOSTICS>"
    )
    proposal = _proposal(checkpoint, 0, "exact True.intro", "reprover")
    checkpoints_file = tmp_path / "checkpoints.jsonl"
    proposals_file = tmp_path / "proposals.jsonl"
    _write_jsonl(checkpoints_file, [checkpoint])
    _write_jsonl(proposals_file, [proposal])

    def fake_evaluator(attempts: list[dict], _batch_size: int):
        assert len(attempts) == 1
        return [
            {
                "before_lean_output": checkpoint["original_lean_output"],
                "after_lean_output": {"goals": [], "diagnostics": []},
                "system_error": None,
            }
        ]

    summary = evaluate_reprover_transitions(
        checkpoints_file,
        proposals_file,
        tmp_path / "results.jsonl",
        tmp_path / "summary.json",
        tmp_path / "report.md",
        evaluator=fake_evaluator,
    )

    result = json.loads((tmp_path / "results.jsonl").read_text().splitlines()[0])
    assert result["initial_code"] == checkpoint["initial_code"]
    assert (
        result["attempted_code"]
        == checkpoint["initial_code"] + "\n  exact True.intro"
    )
    assert result["initial_state"] == checkpoint["initial_state"]
    assert result["after_state"].startswith("<NO_GOALS>")
    assert result["outcome"]["outcome_label"] == "closed"
    assert summary["counts"]["original_proof_locations"] == 1
    assert "original completed Mathlib proof" in (tmp_path / "report.md").read_text()

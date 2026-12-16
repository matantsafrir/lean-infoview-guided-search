"""Tests for the four-way ReProver tactic-outcome audit."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from infoview_data.transition_audit import (
    audit_reprover_transitions,
    compare_goal_states,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )


def _goal(target: str = "P", *, arrow: str = "↦") -> dict:
    return {
        "goal_prefix": "⊢ ",
        "hypotheses": [
            {
                "names": ["h"],
                "type": f"(fun x {arrow} x) P = P",
                "value": None,
            }
        ],
        "target": target,
        "user_name": None,
    }


def _checkpoint(index: int, split: str = "train") -> dict:
    return {
        "checkpoint_id": f"checkpoint-{index}",
        "parent_id": f"parent-{index}",
        "split": split,
        "area": "logic",
        "phase": "middle",
        "cursor": {"token_text": "by"},
        "source": {"continuation_separator": " "},
        "model_input": "h : (fun x ↦ x) P = P\n⊢ P",
        "original_lean_output": {
            "goals": [_goal()],
            "diagnostics": [],
        },
    }


def _result(
    checkpoint: dict,
    index: int,
    category: str,
    goals: list[dict],
    tactic: str,
) -> dict:
    return {
        "proposal_id": f"proposal-{index}",
        "checkpoint_id": checkpoint["checkpoint_id"],
        "parent_id": checkpoint["parent_id"],
        "area": checkpoint["area"],
        "phase": checkpoint["phase"],
        "rank": index + 1,
        "tactic": tactic,
        "model_input": checkpoint["model_input"],
        "analysis": {"category": category},
        "lean_output": {"goals": goals, "diagnostics": []},
        "system_error": None,
    }


def test_goal_comparison_normalizes_known_printer_alias() -> None:
    comparison = compare_goal_states([_goal(arrow="↦")], [_goal(arrow="=>")])
    assert comparison == {
        "stable_equal": False,
        "printer_normalized_equal": True,
        "printer_normalization_required": True,
    }


def test_audit_derives_all_four_labels_and_outputs_reports(tmp_path: Path) -> None:
    checkpoints = [
        _checkpoint(0, "train"),
        _checkpoint(1, "validation"),
        _checkpoint(2, "test"),
        _checkpoint(3, "test"),
    ]
    results = [
        _result(
            checkpoints[0],
            0,
            "recognized_tactic_failure",
            [_goal(arrow="=>")],
            "assumption",
        ),
        _result(
            checkpoints[1],
            1,
            "accepted_with_open_goals",
            [_goal(arrow="=>")],
            "skip",
        ),
        _result(
            checkpoints[2],
            2,
            "accepted_with_open_goals",
            [_goal("Q", arrow="=>")],
            "constructor",
        ),
        _result(
            checkpoints[3],
            3,
            "accepted_closed_goal",
            [],
            "exact h",
        ),
    ]
    source = tmp_path / "reprover"
    _write_jsonl(source / "checkpoints.jsonl", checkpoints)
    _write_jsonl(source / "results.jsonl", results)

    summary = audit_reprover_transitions(
        source,
        tmp_path / "records.jsonl",
        tmp_path / "summary.json",
        tmp_path / "report.md",
        tmp_path / "samples.md",
        sample_per_label=1,
    )

    assert summary["counts"]["labels"] == {
        "changed_open": 1,
        "closed": 1,
        "error": 1,
        "unchanged": 1,
    }
    assert summary["open_state_comparison"] == {
        "accepted_open": 2,
        "stable_equal": 0,
        "printer_normalized_equal": 1,
        "printer_normalization_required": 1,
    }
    assert summary["splits"]["test"]["labels"] == {
        "changed_open": 1,
        "closed": 1,
    }
    assert summary["quality_gate"]["state"] == "passed"
    assert summary["insertion_modes"]["after_by"]["records"] == 4
    records = [
        json.loads(line)
        for line in (tmp_path / "records.jsonl").read_text().splitlines()
    ]
    assert {record["outcome_label"] for record in records} == set(
        summary["counts"]["labels"]
    )
    assert "Unchanged-state caveat" in (tmp_path / "report.md").read_text()
    samples = (tmp_path / "samples.md").read_text()
    assert "## unchanged" in samples
    assert "Tactic: `skip`" in samples


def test_audit_rejects_result_for_missing_checkpoint(tmp_path: Path) -> None:
    checkpoint = _checkpoint(0)
    source = tmp_path / "reprover"
    _write_jsonl(source / "checkpoints.jsonl", [checkpoint])
    result = _result(
        checkpoint,
        0,
        "accepted_closed_goal",
        [],
        "exact h",
    )
    result["checkpoint_id"] = "missing"
    _write_jsonl(source / "results.jsonl", [result])

    with pytest.raises(ValueError, match="missing checkpoint"):
        audit_reprover_transitions(
            source,
            tmp_path / "records.jsonl",
            tmp_path / "summary.json",
            tmp_path / "report.md",
            tmp_path / "samples.md",
        )


def test_audit_marks_contradictory_closed_result_for_review(tmp_path: Path) -> None:
    checkpoint = _checkpoint(0)
    source = tmp_path / "reprover"
    _write_jsonl(source / "checkpoints.jsonl", [checkpoint])
    _write_jsonl(
        source / "results.jsonl",
        [
            _result(
                checkpoint,
                0,
                "accepted_closed_goal",
                [_goal()],
                "exact h",
            )
        ],
    )

    summary = audit_reprover_transitions(
        source,
        tmp_path / "records.jsonl",
        tmp_path / "summary.json",
        tmp_path / "report.md",
        tmp_path / "samples.md",
    )
    assert summary["counts"]["unlabeled"] == 1
    assert summary["integrity"]["issues"] == {
        "closed_category_with_open_goals": 1
    }
    assert summary["quality_gate"]["state"] == "needs_review"


def test_audit_accepts_open_result_reported_only_by_diagnostics(
    tmp_path: Path,
) -> None:
    checkpoint = _checkpoint(0)
    source = tmp_path / "reprover"
    _write_jsonl(source / "checkpoints.jsonl", [checkpoint])
    result = _result(
        checkpoint,
        0,
        "accepted_with_open_goals",
        [],
        "constructor",
    )
    result["lean_output"]["diagnostics"] = [
        {"severity": "error", "message": "unsolved goals\n⊢ P"}
    ]
    _write_jsonl(source / "results.jsonl", [result])

    summary = audit_reprover_transitions(
        source,
        tmp_path / "records.jsonl",
        tmp_path / "summary.json",
        tmp_path / "report.md",
        tmp_path / "samples.md",
    )

    assert summary["counts"]["labels"] == {"changed_open": 1}
    assert summary["counts"]["unlabeled"] == 0
    assert summary["quality_gate"]["state"] == "passed"

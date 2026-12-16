"""Tests for the detailed prediction audit."""

from __future__ import annotations

import json
from pathlib import Path

from infoview_data.prediction_audit import audit_predictions


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _state(goal: str | None, diagnostic: str) -> str:
    goals = (
        "<NO_GOALS>"
        if goal is None
        else f"<GOALS>\n<GOAL>\n{goal}\n</GOAL>\n</GOALS>"
    )
    return (
        f"{goals}\n<DIAGNOSTICS>\n"
        f'<DIAGNOSTIC severity="error">\n{diagnostic}\n</DIAGNOSTIC>\n'
        "</DIAGNOSTICS>"
    )


def test_audit_classifies_all_non_exact_cases(tmp_path: Path) -> None:
    target = _state("p : Prop\n⊢ p", "unsolved")
    variants = [
        target,
        target.replace("p : Prop\n⊢ p", "p : Prop  \n⊢ p"),
        _state("p : Prop\n⊢ p", "different"),
        _state("p : Prop\n⊢ q", "unsolved"),
        _state(None, "unsolved"),
        (
            "<GOALS>\n<GOAL>\np : Prop\n⊢ p\n</GOAL>\n"
            "<GOAL>\nq : Prop\n⊢ q\n</GOAL>\n</GOALS>\n"
            "<DIAGNOSTICS>\n<DIAGNOSTIC severity=\"error\">\n"
            "different\n</DIAGNOSTIC>\n</DIAGNOSTICS>"
        ),
        _state("p : Prop\n⊢ r", "different"),
        "<GOALS>\n<GOAL>\ntruncated",
    ]
    samples = [
        {
            "example_id": f"example-{number}",
            "parent_id": f"parent-{number}",
            "source_kind": "positive",
            "input": "theorem demo : True := by",
            "target": target,
        }
        for number in range(len(variants))
    ]
    predictions = [
        {
            "example_id": f"example-{number}",
            "prediction": prediction,
            "reached_token_limit": False,
        }
        for number, prediction in enumerate(variants)
    ]
    sample_file = tmp_path / "sample.jsonl"
    predictions_file = tmp_path / "predictions.jsonl"
    _write_jsonl(sample_file, samples)
    _write_jsonl(predictions_file, predictions)

    summary = audit_predictions(
        sample_file,
        predictions_file,
        tmp_path / "summary.json",
        tmp_path / "cases.jsonl",
        tmp_path / "report.md",
        tmp_path / "all.md",
        compute_character_similarity=False,
    )

    assert summary["categories"] == {
        "exact": 1,
        "formatting_only": 1,
        "invalid_output_format": 1,
        "goals_exact_diagnostics_differ": 1,
        "diagnostics_exact_goals_differ": 1,
        "wrong_goals_vs_no_goals": 1,
        "wrong_number_of_goals": 1,
        "wrong_goal_content": 1,
    }
    assert summary["counts"]["non_exact"] == 7
    assert len((tmp_path / "cases.jsonl").read_text().splitlines()) == 7
    assert "all **7** non-exact cases" in (tmp_path / "report.md").read_text()

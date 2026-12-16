"""Tests for the frozen active-goal probe experiment plan."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from infoview_data.probe_plan import prepare_active_goal_probe_plan


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _fixture_inputs(root: Path) -> tuple[Path, Path]:
    labels_dir = root / "labels"
    lengths = []
    for split in ("validation", "test"):
        labels = []
        row_index = 0
        for source in ("positive", "reprover"):
            for prompt_tokens in (10, 20):
                for label in (0, 1):
                    for repeat in range(2):
                        example_id = (
                            f"{split}-{source}-{prompt_tokens}-{label}-{repeat}"
                        )
                        parent_id = f"{split}-parent-{row_index // 2}"
                        input_hash = hashlib.sha256(example_id.encode()).hexdigest()
                        labels.append(
                            {
                                "schema_version": "1.0.0",
                                "classifier": "lean_target_active_goals_v1",
                                "example_id": example_id,
                                "parent_id": parent_id,
                                "split": split,
                                "source_kind": source,
                                "row_index": row_index,
                                "input_sha256": input_hash,
                                "label": label,
                                "label_name": (
                                    "active_goals" if label else "no_active_goals"
                                ),
                            }
                        )
                        lengths.append(
                            {
                                "example_id": example_id,
                                "parent_id": parent_id,
                                "split": split,
                                "source_kind": source,
                                "prompt_tokens": prompt_tokens,
                                "active_goals": bool(label),
                            }
                        )
                        row_index += 1
        _write_jsonl(labels_dir / f"{split}_labels.jsonl", labels)
    lengths_file = root / "lengths.jsonl"
    _write_jsonl(lengths_file, lengths)
    return labels_dir, lengths_file


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_probe_plan_freezes_folds_controls_and_pilots(tmp_path: Path) -> None:
    labels, lengths = _fixture_inputs(tmp_path)
    output = tmp_path / "plan"
    summary = prepare_active_goal_probe_plan(
        labels,
        lengths,
        output,
        tmp_path / "summary.json",
        tmp_path / "report.md",
        fold_count=2,
        pilot_per_split=8,
        seed="fixture-seed",
    )

    validation = _read(output / "validation_manifest.jsonl")
    test = _read(output / "test_manifest.jsonl")
    matched = _read(output / "test_length_source_matched.jsonl")
    pilot_validation = _read(output / "pilot_validation_manifest.jsonl")
    pilot_test = _read(output / "pilot_test_manifest.jsonl")

    assert len(validation) == len(test) == len(matched) == 16
    assert len(pilot_validation) == len(pilot_test) == 8
    assert all("fold" in row for row in pilot_validation)
    parent_folds = {}
    for row in validation:
        parent_folds.setdefault(row["parent_id"], set()).add(row["fold"])
    assert all(len(folds) == 1 for folds in parent_folds.values())
    assert {row["fold"] for row in validation} == {0, 1}
    for rows in (matched, pilot_validation, pilot_test):
        active = sorted(
            (row["source_kind"], row["prompt_tokens"])
            for row in rows
            if row["label"] == 1
        )
        inactive = sorted(
            (row["source_kind"], row["prompt_tokens"])
            for row in rows
            if row["label"] == 0
        )
        assert active == inactive
    assert summary["quality_gate"] == {
        "join": "passed",
        "cross_split_parent_overlap": 0,
        "parents_in_multiple_folds": 0,
        "matched_test_exact": True,
        "pilot_validation_exact": True,
        "pilot_test_exact": True,
        "test_labels_used_for_folds": False,
    }
    assert "Temporary validation folds" in (tmp_path / "report.md").read_text()


def test_probe_plan_is_deterministic(tmp_path: Path) -> None:
    labels, lengths = _fixture_inputs(tmp_path)
    first = tmp_path / "first"
    second = tmp_path / "second"
    for output in (first, second):
        prepare_active_goal_probe_plan(
            labels,
            lengths,
            output,
            output / "summary.json",
            output / "report.md",
            fold_count=2,
            pilot_per_split=8,
            seed="same-seed",
        )

    for filename in (
        "validation_manifest.jsonl",
        "test_manifest.jsonl",
        "test_length_source_matched.jsonl",
        "pilot_validation_manifest.jsonl",
        "pilot_test_manifest.jsonl",
    ):
        assert (first / filename).read_bytes() == (second / filename).read_bytes()


def test_probe_plan_rejects_label_length_disagreement(tmp_path: Path) -> None:
    labels, lengths = _fixture_inputs(tmp_path)
    records = _read(lengths)
    records[0]["active_goals"] = not records[0]["active_goals"]
    _write_jsonl(lengths, records)

    with pytest.raises(ValueError, match="Goal-status mismatch"):
        prepare_active_goal_probe_plan(
            labels,
            lengths,
            tmp_path / "plan",
            tmp_path / "summary.json",
            tmp_path / "report.md",
            fold_count=2,
            pilot_per_split=8,
        )

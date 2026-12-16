"""Tests for the Lean-derived active-goal probe labels."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from infoview_data.probe_labels import prepare_active_goal_probe_labels


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _build_split(root: Path, split: str) -> None:
    data = [
        {
            "input": f"theorem {split}_open : True := by",
            "target": "<GOALS>\n<GOAL>\n⊢ True\n</GOAL>\n</GOALS>",
        },
        {
            "input": f"theorem {split}_closed : True := by trivial",
            "target": "<NO_GOALS>\n<NO_DIAGNOSTICS>",
        },
    ]
    index = [
        {
            "example_id": f"{split}-open",
            "parent_id": f"{split}-parent-open",
            "split": split,
            "source_kind": "positive",
        },
        {
            "example_id": f"{split}-closed",
            "parent_id": f"{split}-parent-closed",
            "split": split,
            "source_kind": "reprover",
        },
    ]
    _write_jsonl(root / "data" / f"{split}.jsonl", data)
    _write_jsonl(root / "index" / f"{split}.index.jsonl", index)


def test_probe_labels_are_lean_derived_and_exclude_training(tmp_path: Path) -> None:
    for split in ("validation", "test"):
        _build_split(tmp_path, split)

    summary = prepare_active_goal_probe_labels(
        tmp_path / "data",
        tmp_path / "index",
        tmp_path / "labels",
        tmp_path / "summary.json",
        tmp_path / "report.md",
    )

    validation = [
        json.loads(line)
        for line in (tmp_path / "labels" / "validation_labels.jsonl")
        .read_text()
        .splitlines()
    ]
    assert [(row["label"], row["label_name"]) for row in validation] == [
        (1, "active_goals"),
        (0, "no_active_goals"),
    ]
    assert all("input" not in row and "target" not in row for row in validation)
    assert all(len(row["input_sha256"]) == 64 for row in validation)
    assert not (tmp_path / "labels" / "train_labels.jsonl").exists()
    assert summary["quality_gate"] == {
        "alignment": "passed",
        "duplicate_example_ids": 0,
        "cross_split_parent_overlap": 0,
        "both_labels_present": True,
        "training_examples_exported": 0,
    }
    assert summary["splits"]["validation"]["labels"] == {
        "active_goals": 1,
        "no_active_goals": 1,
    }
    assert "At which layers" in (tmp_path / "report.md").read_text()


def test_probe_labels_reject_parent_leakage_between_splits(tmp_path: Path) -> None:
    for split in ("validation", "test"):
        _build_split(tmp_path, split)
    test_index = tmp_path / "index" / "test.index.jsonl"
    records = [json.loads(line) for line in test_index.read_text().splitlines()]
    records[0]["parent_id"] = "validation-parent-open"
    _write_jsonl(test_index, records)

    with pytest.raises(ValueError, match="proof parents in both"):
        prepare_active_goal_probe_labels(
            tmp_path / "data",
            tmp_path / "index",
            tmp_path / "labels",
            tmp_path / "summary.json",
            tmp_path / "report.md",
        )


def test_probe_labels_reject_dataset_index_mismatch(tmp_path: Path) -> None:
    for split in ("validation", "test"):
        _build_split(tmp_path, split)
    test_index = tmp_path / "index" / "test.index.jsonl"
    test_index.write_text(test_index.read_text().splitlines()[0] + "\n")

    with pytest.raises(ValueError, match="Dataset/index length mismatch"):
        prepare_active_goal_probe_labels(
            tmp_path / "data",
            tmp_path / "index",
            tmp_path / "labels",
            tmp_path / "summary.json",
            tmp_path / "report.md",
        )

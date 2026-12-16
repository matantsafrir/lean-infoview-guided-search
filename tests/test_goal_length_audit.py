"""Tests for the active-goal versus prompt-length audit."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from infoview_data.goal_length_audit import audit_active_goal_length


class _XCountingTokenizer:
    model_max_length = 32768
    init_kwargs = {"_commit_hash": "test-revision"}

    def __call__(self, texts, *, add_special_tokens, truncation):
        assert add_special_tokens is False
        assert truncation is False
        return {"input_ids": [list(range(text.count("x"))) for text in texts]}


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _build_split(root: Path, split: str) -> None:
    records = []
    indexes = []
    examples = (
        (1, True, "positive"),
        (2, True, "reprover"),
        (5, False, "positive"),
        (6, False, "reprover"),
    )
    for number, (length, active, source) in enumerate(examples):
        records.append(
            {
                "input": "x" * length,
                "target": (
                    "<GOALS>\n<GOAL>\n⊢ True\n</GOAL>\n</GOALS>"
                    if active
                    else "<NO_GOALS>"
                ),
            }
        )
        indexes.append(
            {
                "example_id": f"{split}-{number}",
                "parent_id": f"{split}-parent-{number}",
                "source_kind": source,
                "split": split,
            }
        )
    _write_jsonl(root / "data" / f"{split}.jsonl", records)
    _write_jsonl(root / "index" / f"{split}.index.jsonl", indexes)


def test_audit_detects_a_perfect_shorter_means_active_shortcut(
    tmp_path: Path,
) -> None:
    for split in ("train", "validation", "test"):
        _build_split(tmp_path, split)

    summary = audit_active_goal_length(
        tmp_path / "data",
        tmp_path / "index",
        tmp_path / "records.jsonl",
        tmp_path / "summary.json",
        tmp_path / "report.md",
        tokenizer_loader=lambda _model: _XCountingTokenizer(),
        batch_size=2,
        bin_count=2,
    )

    assert summary["counts"] == {
        "records": 12,
        "sources": {"positive": 6, "reprover": 6},
    }
    assert summary["splits"]["test"]["all"]["active_rate"] == 0.5
    assert summary["splits"]["test"]["all"]["prompt_tokens"]["active"][
        "mean"
    ] == 1.5
    assert summary["splits"]["test"]["all"]["prompt_tokens"]["no_goals"][
        "mean"
    ] == 5.5
    assert summary["length_only_control"]["rule"] == {
        "direction": "shorter_is_active",
        "threshold_tokens": 2,
        "fitted_on": "train",
    }
    assert (
        summary["length_only_control"]["metrics"]["test"]["all"][
            "balanced_accuracy"
        ]
        == 1.0
    )
    assert len((tmp_path / "records.jsonl").read_text().splitlines()) == 12
    assert (tmp_path / "summary.json").is_file()
    assert "Length-only control" in (tmp_path / "report.md").read_text()


def test_audit_rejects_an_unrecognized_goal_label(tmp_path: Path) -> None:
    for split in ("train", "validation", "test"):
        _build_split(tmp_path, split)
    first_file = tmp_path / "data" / "train.jsonl"
    records = [json.loads(line) for line in first_file.read_text().splitlines()]
    records[0]["target"] = "not an Infoview target"
    _write_jsonl(first_file, records)

    with pytest.raises(ValueError, match="does not begin"):
        audit_active_goal_length(
            tmp_path / "data",
            tmp_path / "index",
            tmp_path / "records.jsonl",
            tmp_path / "summary.json",
            tmp_path / "report.md",
            tokenizer_loader=lambda _model: _XCountingTokenizer(),
            bin_count=2,
        )


def test_audit_rejects_dataset_index_mismatch(tmp_path: Path) -> None:
    for split in ("train", "validation", "test"):
        _build_split(tmp_path, split)
    index_file = tmp_path / "index" / "validation.index.jsonl"
    lines = index_file.read_text().splitlines()
    index_file.write_text("\n".join(lines[:-1]) + "\n")

    with pytest.raises(ValueError, match="Dataset/index length mismatch"):
        audit_active_goal_length(
            tmp_path / "data",
            tmp_path / "index",
            tmp_path / "records.jsonl",
            tmp_path / "summary.json",
            tmp_path / "report.md",
            tokenizer_loader=lambda _model: _XCountingTokenizer(),
            bin_count=2,
        )

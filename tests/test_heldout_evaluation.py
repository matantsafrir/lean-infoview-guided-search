"""Tests for the one-time held-out test workflow."""

from __future__ import annotations

import json
from pathlib import Path

from infoview_data.heldout_evaluation import (
    merge_heldout_predictions,
    prepare_heldout_evaluation,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_prepare_and_merge_complete_heldout_test(tmp_path: Path) -> None:
    data_directory = tmp_path / "data"
    index_directory = tmp_path / "index"
    target = "<NO_GOALS>\n<NO_DIAGNOSTICS>"
    records = [
        {"input": f"theorem demo{number} : True := by", "target": target}
        for number in range(7)
    ]
    indexes = [
        {
            "example_id": f"example-{number}",
            "parent_id": f"parent-{number // 2}",
            "source_kind": "positive" if number % 2 == 0 else "reprover",
            "split": "test",
        }
        for number in range(7)
    ]
    _write_jsonl(data_directory / "test.jsonl", records)
    _write_jsonl(index_directory / "test.index.jsonl", indexes)
    sample = tmp_path / "heldout" / "sample.jsonl"
    shards = tmp_path / "heldout" / "shards"

    preparation = prepare_heldout_evaluation(
        data_directory,
        index_directory,
        sample,
        shards,
        tmp_path / "heldout" / "preparation.json",
        parts=2,
    )

    assert preparation["counts"]["records"] == 7
    assert sum(preparation["partition"]["records"]) == 7
    assert [record["position"] for record in _read_jsonl(sample)] == list(range(7))

    prediction_parts = tmp_path / "heldout" / "prediction_parts"
    for part in range(2):
        shard = _read_jsonl(shards / f"part-{part:02d}.jsonl")
        _write_jsonl(
            prediction_parts / f"part-{part:02d}.jsonl",
            [
                {
                    "example_id": record["example_id"],
                    "prediction": target,
                    "reached_token_limit": False,
                    "model": {"requested_model": "fake"},
                    "generation": {"method": "greedy"},
                }
                for record in shard
            ],
        )

    output = tmp_path / "heldout" / "predictions.jsonl"
    summary = merge_heldout_predictions(
        sample,
        shards,
        prediction_parts,
        output,
        tmp_path / "heldout" / "summary.json",
        tmp_path / "report.md",
        parts=2,
        compute_character_similarity=False,
    )

    assert summary["split"] == "test"
    assert summary["metrics"]["exact_match"] == 1.0
    assert summary["metrics"]["goal_blocks_exact"] == 1.0
    assert summary["metrics"]["diagnostic_blocks_exact"] == 1.0
    assert summary["metrics"]["mean_character_similarity"] is None
    assert [record["example_id"] for record in _read_jsonl(output)] == [
        f"example-{number}" for number in range(7)
    ]

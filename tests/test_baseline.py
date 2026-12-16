"""Tests for the frozen pretrained-model baseline workflow."""

from __future__ import annotations

import json
from pathlib import Path

from infoview_data.baseline import (
    _valid_infoview_format,
    evaluate_baseline_predictions,
    generate_baseline_predictions,
    prepare_baseline_sample,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _records(count: int) -> tuple[list[dict], list[dict]]:
    data = []
    indexes = []
    for number in range(count):
        data.append(
            {
                "input": f"theorem demo{number} : True := by",
                "target": "<NO_GOALS>\n<NO_DIAGNOSTICS>",
            }
        )
        indexes.append(
            {
                "example_id": f"example-{number}",
                "parent_id": f"parent-{number}",
                "source_kind": "positive" if number % 2 == 0 else "reprover",
                "split": "validation",
            }
        )
    return data, indexes


def test_baseline_sample_is_deterministic_and_validation_only(tmp_path: Path) -> None:
    data, indexes = _records(10)
    data_dir = tmp_path / "data"
    index_dir = tmp_path / "index"
    _write_jsonl(data_dir / "validation.jsonl", data)
    _write_jsonl(index_dir / "validation.index.jsonl", indexes)
    first = tmp_path / "first.jsonl"
    second = tmp_path / "second.jsonl"

    summary = prepare_baseline_sample(
        data_dir,
        index_dir,
        first,
        tmp_path / "first-summary.json",
        count=4,
        seed="fixed",
    )
    prepare_baseline_sample(
        data_dir,
        index_dir,
        second,
        tmp_path / "second-summary.json",
        count=4,
        seed="fixed",
    )

    assert first.read_bytes() == second.read_bytes()
    assert summary["counts"]["records"] == 4
    assert all(record["schema_version"] == "1.0.0" for record in _read(first))


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_infoview_format_check_handles_long_malformed_output() -> None:
    assert _valid_infoview_format("<NO_GOALS>\n<NO_DIAGNOSTICS>")
    assert _valid_infoview_format(
        "<GOALS>\n<GOAL>\np : Prop\n⊢ p\n</GOAL>\n</GOALS>\n"
        "<DIAGNOSTICS>\n<DIAGNOSTIC severity=\"error\">\n"
        "unsolved\n</DIAGNOSTIC>\n</DIAGNOSTICS>"
    )
    assert not _valid_infoview_format(
        "<GOALS>\n<GOAL>\n" + "repeated text " * 100_000
    )


def test_generation_persists_batches_and_resumes(tmp_path: Path) -> None:
    sample = tmp_path / "sample.jsonl"
    predictions = tmp_path / "predictions.jsonl"
    records = [
        {
            "schema_version": "1.0.0",
            "example_id": f"example-{number}",
            "input": f"input {number}",
            "target": "<NO_GOALS>\n<NO_DIAGNOSTICS>",
            "parent_id": f"parent-{number}",
            "source_kind": "positive",
        }
        for number in range(3)
    ]
    _write_jsonl(sample, records)

    def fake_generator(
        prompts, model_name, batch_size, max_new_tokens, progress, persist_batch
    ):
        assert len(prompts) == 3
        metadata = {"requested_model": model_name, "device": "fake"}
        generated = [
            {
                "prediction": "<NO_GOALS>\n<NO_DIAGNOSTICS>",
                "generated_tokens": 5,
                "reached_token_limit": False,
            }
            for _ in prompts
        ]
        persist_batch(generated[:2], metadata)
        assert len(_read(predictions)) == 2
        persist_batch(generated[2:], metadata)
        return generated, metadata

    summary = generate_baseline_predictions(
        sample,
        predictions,
        generator=fake_generator,
        batch_size=2,
        max_new_tokens=20,
    )
    assert summary["records"] == 3

    resumed = generate_baseline_predictions(
        sample,
        predictions,
        generator=lambda *_args: (_ for _ in ()).throw(AssertionError()),
        batch_size=2,
        max_new_tokens=20,
    )
    assert resumed["records"] == 3
    assert resumed["resumed"] == 3


def test_evaluation_scores_exact_and_malformed_predictions(tmp_path: Path) -> None:
    sample = tmp_path / "sample.jsonl"
    predictions = tmp_path / "predictions.jsonl"
    target = "<NO_GOALS>\n<NO_DIAGNOSTICS>"
    _write_jsonl(
        sample,
        [
            {
                "example_id": "exact",
                "source_kind": "positive",
                "target": target,
            },
            {
                "example_id": "wrong",
                "source_kind": "reprover",
                "target": target,
            },
        ],
    )
    shared = {
        "model": {"requested_model": "fake"},
        "generation": {"method": "greedy"},
        "reached_token_limit": False,
    }
    _write_jsonl(
        predictions,
        [
            {"example_id": "exact", "prediction": target, **shared},
            {"example_id": "wrong", "prediction": "Lean code", **shared},
        ],
    )

    summary = evaluate_baseline_predictions(
        sample,
        predictions,
        tmp_path / "summary.json",
        tmp_path / "report.md",
    )

    assert summary["metrics"]["exact_match"] == 0.5
    assert summary["metrics"]["valid_infoview_format"] == 0.5
    assert (tmp_path / "report.md").is_file()

    parallel = evaluate_baseline_predictions(
        sample,
        predictions,
        tmp_path / "parallel-summary.json",
        tmp_path / "parallel-report.md",
        workers=2,
    )
    assert parallel["metrics"] == summary["metrics"]
    assert parallel["scoring_workers"] == 2

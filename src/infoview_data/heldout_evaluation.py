"""Prepare and merge the one-time held-out test evaluation."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
import json
from pathlib import Path
from typing import Any

from infoview_data.baseline import evaluate_baseline_predictions
from infoview_data.extract import PROJECT_ROOT
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file
from infoview_data.token_audit import DEFAULT_FINAL_DATASET, DEFAULT_FINAL_INDEX


HELDOUT_SCHEMA_VERSION = "1.0.0"
DEFAULT_HELDOUT_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "qwen_sft_heldout_test"
)
DEFAULT_HELDOUT_SAMPLE = DEFAULT_HELDOUT_DIRECTORY / "sample.jsonl"
DEFAULT_HELDOUT_SHARDS = DEFAULT_HELDOUT_DIRECTORY / "shards"
DEFAULT_HELDOUT_PREDICTION_PARTS = DEFAULT_HELDOUT_DIRECTORY / "prediction_parts"
DEFAULT_HELDOUT_PREDICTIONS = DEFAULT_HELDOUT_DIRECTORY / "predictions.jsonl"
DEFAULT_HELDOUT_PREPARATION = DEFAULT_HELDOUT_DIRECTORY / "preparation.json"
DEFAULT_HELDOUT_SUMMARY = DEFAULT_HELDOUT_DIRECTORY / "summary.json"
DEFAULT_HELDOUT_REPORT = PROJECT_ROOT / "reports" / "qwen_sft_heldout_test.md"
DEFAULT_HELDOUT_PARTS = 2


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error
    return records


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    _atomic_write_text(
        path.expanduser().resolve(),
        "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            for record in records
        ),
    )


def _part_path(directory: Path, part: int) -> Path:
    return directory / f"part-{part:02d}.jsonl"


def prepare_heldout_evaluation(
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    sample_file: Path = DEFAULT_HELDOUT_SAMPLE,
    shards_directory: Path = DEFAULT_HELDOUT_SHARDS,
    summary_file: Path = DEFAULT_HELDOUT_PREPARATION,
    *,
    parts: int = DEFAULT_HELDOUT_PARTS,
) -> dict[str, Any]:
    """Attach analysis metadata and balance the untouched test split."""
    if parts <= 0:
        raise ValueError("Held-out evaluation requires at least one part")
    dataset_file = dataset_directory / "test.jsonl"
    index_file = index_directory / "test.index.jsonl"
    records = _read_jsonl(dataset_file)
    indexes = _read_jsonl(index_file)
    if len(records) != len(indexes):
        raise ValueError("Held-out test data and index have different lengths")
    if not records:
        raise ValueError("Held-out test split is empty")

    samples = []
    for position, (record, index) in enumerate(zip(records, indexes, strict=True)):
        if set(record) != {"input", "target"}:
            raise ValueError("Held-out model data contains unexpected fields")
        if index["split"] != "test":
            raise ValueError("Held-out evaluation may use the test split only")
        samples.append(
            {
                "schema_version": HELDOUT_SCHEMA_VERSION,
                "position": position,
                "example_id": index["example_id"],
                "parent_id": index["parent_id"],
                "source_kind": index["source_kind"],
                "input": record["input"],
                "target": record["target"],
            }
        )
    if len({sample["example_id"] for sample in samples}) != len(samples):
        raise ValueError("Held-out test example identifiers are not unique")

    # Character count is a tokenizer-free proxy for generation work. Greedily
    # assigning each next record to the lightest part keeps both GPU jobs similar.
    part_records: list[list[dict[str, Any]]] = [[] for _ in range(parts)]
    part_work = [0] * parts
    for sample in samples:
        part = min(range(parts), key=lambda candidate: (part_work[candidate], candidate))
        part_records[part].append(sample)
        part_work[part] += len(sample["input"]) + len(sample["target"])

    _write_jsonl(sample_file, samples)
    shards_directory.mkdir(parents=True, exist_ok=True)
    for part, selected in enumerate(part_records):
        _write_jsonl(_part_path(shards_directory, part), selected)
    summary = {
        "schema_version": HELDOUT_SCHEMA_VERSION,
        "state": "prepared",
        "split": "test",
        "selection": "all_heldout_test_examples",
        "counts": {
            "records": len(samples),
            "parents": len({sample["parent_id"] for sample in samples}),
            "source_kinds": dict(
                sorted(Counter(sample["source_kind"] for sample in samples).items())
            ),
        },
        "partition": {
            "method": "greedy_character_work_balance_in_original_order",
            "parts": parts,
            "records": [len(selected) for selected in part_records],
            "estimated_character_work": part_work,
        },
        "source": {
            "dataset_sha256": _sha256_file(dataset_file),
            "index_sha256": _sha256_file(index_file),
        },
        "artifacts": {
            "sample_file": str(sample_file),
            "sample_sha256": _sha256_file(sample_file),
            "shards": [
                {
                    "file": str(_part_path(shards_directory, part)),
                    "sha256": _sha256_file(_part_path(shards_directory, part)),
                }
                for part in range(parts)
            ],
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    return summary


def merge_heldout_predictions(
    sample_file: Path = DEFAULT_HELDOUT_SAMPLE,
    shards_directory: Path = DEFAULT_HELDOUT_SHARDS,
    prediction_parts_directory: Path = DEFAULT_HELDOUT_PREDICTION_PARTS,
    output_file: Path = DEFAULT_HELDOUT_PREDICTIONS,
    summary_file: Path = DEFAULT_HELDOUT_SUMMARY,
    report_file: Path = DEFAULT_HELDOUT_REPORT,
    *,
    parts: int = DEFAULT_HELDOUT_PARTS,
    workers: int = 1,
    compute_character_similarity: bool = True,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Validate, reorder, merge, and score all held-out predictions."""
    if parts <= 0:
        raise ValueError("Held-out evaluation requires at least one part")
    master = _read_jsonl(sample_file)
    if progress is not None:
        progress(f"Loaded {len(master)} held-out references")
    predictions_by_id: dict[str, dict[str, Any]] = {}
    for part in range(parts):
        shard = _read_jsonl(_part_path(shards_directory, part))
        predictions = _read_jsonl(_part_path(prediction_parts_directory, part))
        if len(shard) != len(predictions):
            raise ValueError(f"Held-out prediction part {part} is incomplete")
        if progress is not None:
            progress(f"Loaded prediction part {part + 1}/{parts}: {len(predictions)}")
        for sample, prediction in zip(shard, predictions, strict=True):
            example_id = sample["example_id"]
            if prediction.get("example_id") != example_id:
                raise ValueError(f"Held-out prediction part {part} has wrong order")
            if example_id in predictions_by_id:
                raise ValueError("Held-out predictions contain duplicate identifiers")
            predictions_by_id[example_id] = prediction
    expected_ids = [sample["example_id"] for sample in master]
    if set(expected_ids) != set(predictions_by_id):
        raise ValueError("Held-out predictions do not cover the complete test set")
    ordered = [predictions_by_id[example_id] for example_id in expected_ids]
    _write_jsonl(output_file, ordered)
    if progress is not None:
        progress(f"Merged {len(ordered)} predictions; scoring now")
    return evaluate_baseline_predictions(
        sample_file,
        output_file,
        summary_file,
        report_file,
        purpose="final_heldout_test_evaluation",
        title="Qwen2.5-Coder-3B held-out test evaluation",
        split="test",
        workers=workers,
        compute_character_similarity=compute_character_similarity,
    )

"""Tests for the zero/one/multiple-goal probing pipeline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from infoview_data.goal_count_probe import (
    compare_goal_count_probes,
    prepare_goal_count_probe,
    train_goal_count_probe_layer,
)
from infoview_data.shards import _sha256_file


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def _target(count: int) -> str:
    if count == 0:
        return "<NO_GOALS>"
    goals = "\n".join("<GOAL>\n⊢ True\n</GOAL>" for _ in range(count))
    return f"<GOALS>\n{goals}\n</GOALS>"


def test_prepare_goal_count_probe_preserves_folds_and_matches_classes(
    tmp_path: Path,
) -> None:
    for split in ("validation", "test"):
        data = []
        indexes = []
        plan = []
        for index, count in enumerate((0, 1, 2, 0, 1, 3)):
            text = f"example-{split}-{index}"
            example_id = f"{split}-{index}"
            data.append({"input": text, "target": _target(count)})
            indexes.append(
                {
                    "example_id": example_id,
                    "parent_id": f"{split}-parent-{index}",
                    "source_kind": "positive",
                    "split": split,
                }
            )
            row = {
                "example_id": example_id,
                "parent_id": f"{split}-parent-{index}",
                "source_kind": "positive",
                "split": split,
                "row_index": index,
                "input_sha256": hashlib.sha256(text.encode()).hexdigest(),
                "prompt_tokens": 10,
                "label": int(count > 0),
                "label_name": "active_goals" if count else "no_active_goals",
            }
            if split == "validation":
                row["fold"] = index % 2
            plan.append(row)
        _write_jsonl(tmp_path / "data" / f"{split}.jsonl", data)
        _write_jsonl(tmp_path / "index" / f"{split}.index.jsonl", indexes)
        _write_jsonl(tmp_path / "active" / f"{split}_manifest.jsonl", plan)

    summary = prepare_goal_count_probe(
        tmp_path / "data",
        tmp_path / "index",
        tmp_path / "active",
        tmp_path / "goal-count",
        tmp_path / "summary.json",
        tmp_path / "report.md",
    )

    assert summary["datasets"]["validation"]["labels"] == {
        "zero_goals": 2,
        "one_goal": 2,
        "multiple_goals": 2,
    }
    assert summary["datasets"]["matched_test"]["records"] == 6
    validation = [
        json.loads(line)
        for line in (tmp_path / "goal-count" / "validation_manifest.jsonl")
        .read_text()
        .splitlines()
    ]
    assert [row["fold"] for row in validation] == [0, 1, 0, 1, 0, 1]


def _activation_fixture(
    root: Path, manifests: Path, model_key: str, signal: float
) -> Path:
    model_root = root / model_key
    for split in ("validation", "test"):
        count = 30
        labels = np.asarray([index % 3 for index in range(count)])
        rng = np.random.default_rng(4 if split == "validation" else 5)
        activations = rng.normal(size=(count, 3, 8)).astype(np.float16)
        for layer in range(3):
            for row, label in enumerate(labels):
                activations[row, layer, label] += signal * (layer + 1)
        directory = model_root / split
        directory.mkdir(parents=True)
        activation_file = directory / "shard-00000.npy"
        np.save(activation_file, activations, allow_pickle=False)
        rows = []
        for index, label in enumerate(labels):
            row = {
                "example_id": f"{split}-{index}",
                "parent_id": f"{split}-parent-{index}",
                "split": split,
                "source_kind": "positive" if index < 15 else "reprover",
                "row_index": index,
                "input_sha256": f"{index:064x}",
                "prompt_tokens": 10 + index % 3,
                "label": int(label > 0),
                "label_name": "active_goals" if label else "no_active_goals",
                "activation_row": index,
                "activation_shard": 0,
            }
            rows.append(row)
        metadata_file = directory / "shard-00000.jsonl"
        _write_jsonl(metadata_file, rows)
        state = {
            "state": "complete",
            "signature": {"model_key": model_key},
            "model": {
                "requested_model": f"fake-{model_key}",
                "representation_count": 3,
                "hidden_size": 8,
            },
            "completed_records": count,
            "shards": [
                {
                    "start": 0,
                    "end": count,
                    "activations_file": activation_file.name,
                    "activations_sha256": _sha256_file(activation_file),
                    "metadata_file": metadata_file.name,
                    "metadata_sha256": _sha256_file(metadata_file),
                }
            ],
        }
        (directory / "state.json").write_text(json.dumps(state))
        manifest_rows = []
        for index, label in enumerate(labels):
            row = {
                **rows[index],
                "label": int(label),
                "label_name": ("zero_goals", "one_goal", "multiple_goals")[label],
                "goal_count": int(label),
            }
            row.pop("activation_row")
            row.pop("activation_shard")
            if split == "validation":
                row["fold"] = index % 5
            manifest_rows.append(row)
        if not (manifests / f"{split}_manifest.jsonl").exists():
            _write_jsonl(manifests / f"{split}_manifest.jsonl", manifest_rows)
        if split == "test" and not (manifests / "matched_test_manifest.jsonl").exists():
            _write_jsonl(manifests / "matched_test_manifest.jsonl", manifest_rows)
    return model_root


def test_train_and_compare_goal_count_layers(tmp_path: Path) -> None:
    activations = tmp_path / "activations"
    manifests = tmp_path / "manifests"
    probes = tmp_path / "probes"
    for model_key, signal in (("base", 0.4), ("sft", 1.0)):
        model_root = _activation_fixture(
            activations, manifests, model_key, signal
        )
        for layer in range(3):
            summary = train_goal_count_probe_layer(
                model_root,
                manifests,
                probes / model_key / f"layer-{layer:02d}",
                model_key=model_key,
                layer=layer,
                regularization_grid=(0.1,),
                seed=7,
                maximum_iterations=200,
                random_control_repeats=2,
            )
            assert summary["counts"]["matched_test"] == 30
            assert len(summary["evaluation"]["natural_test"]["recall_by_class"]) == 3

    comparison = compare_goal_count_probes(
        probes,
        tmp_path / "comparison.json",
        tmp_path / "results.md",
    )
    assert comparison["representation_count"] == 3
    assert len(comparison["layers"]) == 3
    assert comparison["quality_gate"]["all_representations_present"] is True
    assert "Chance is 33.3%" in (tmp_path / "results.md").read_text()

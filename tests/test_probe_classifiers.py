"""Tests for regularized active-goal pilot classifiers."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from infoview_data.probe_classifiers import (
    compare_active_goal_probe_full,
    compare_active_goal_probe_pilot,
    train_active_goal_probe_full_layer,
    train_active_goal_probe_pilot,
)
from infoview_data.shards import _sha256_file


def _write_activation_split(
    directory: Path,
    *,
    model_key: str,
    split: str,
    signal: float,
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    count = 40
    representations = 4
    hidden_size = 8
    rng = np.random.default_rng(100 if split == "validation" else 200)
    labels = np.asarray([index % 2 for index in range(count)])
    activations = rng.normal(
        size=(count, representations, hidden_size)
    ).astype(np.float16)
    signed = labels * 2 - 1
    for layer in range(representations):
        activations[:, layer, 0] += signed * signal * (layer + 1)
    activation_file = directory / "shard-00000.npy"
    with activation_file.open("wb") as stream:
        np.save(stream, activations, allow_pickle=False)
    metadata = []
    for index, label in enumerate(labels):
        row = {
            "schema_version": "1.0.0",
            "example_id": f"{split}-{index}",
            "parent_id": f"{split}-parent-{index}",
            "split": split,
            "source_kind": "positive" if index < 20 else "reprover",
            "row_index": index,
            "input_sha256": f"{index:064x}",
            "prompt_tokens": 10 + index % 4,
            "label": int(label),
            "label_name": "active_goals" if label else "no_active_goals",
            "activation_row": index,
            "activation_shard": 0,
        }
        if split == "validation":
            row["fold"] = index % 5
        metadata.append(row)
    metadata_file = directory / "shard-00000.jsonl"
    metadata_file.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in metadata)
    )
    state = {
        "schema_version": "1.0.0",
        "state": "complete",
        "signature": {
            "model_key": model_key,
            "expected_records": count,
        },
        "model": {
            "requested_model": f"fake-{model_key}",
            "representation_count": representations,
            "hidden_size": hidden_size,
        },
        "completed_records": count,
        "activation_shape": [count, representations, hidden_size],
        "shards": [
            {
                "shard": 0,
                "start": 0,
                "end": count,
                "records": count,
                "shape": [count, representations, hidden_size],
                "dtype": "float16",
                "activations_file": activation_file.name,
                "activations_sha256": _sha256_file(activation_file),
                "metadata_file": metadata_file.name,
                "metadata_sha256": _sha256_file(metadata_file),
            }
        ],
    }
    (directory / "state.json").write_text(json.dumps(state, sort_keys=True))


def _model_activations(root: Path, model_key: str, signal: float) -> Path:
    directory = root / model_key
    for split in ("validation", "test"):
        _write_activation_split(
            directory / split,
            model_key=model_key,
            split=split,
            signal=signal,
        )
    return directory


def _matched_test_manifest(path: Path) -> Path:
    records = []
    for index in range(40):
        label = index % 2
        records.append(
            {
                "schema_version": "1.0.0",
                "example_id": f"test-{index}",
                "parent_id": f"test-parent-{index}",
                "split": "test",
                "source_kind": "positive" if index < 20 else "reprover",
                "row_index": index,
                "input_sha256": f"{index:064x}",
                "prompt_tokens": 10 + index % 4,
                "label": label,
                "label_name": "active_goals" if label else "no_active_goals",
            }
        )
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in records)
    )
    return path


def test_train_probe_selects_regularization_and_saves_weights(tmp_path: Path) -> None:
    activations = _model_activations(tmp_path / "activations", "base", 1.0)
    output = tmp_path / "probes" / "base"
    summary = train_active_goal_probe_pilot(
        activations,
        output,
        model_key="base",
        selected_layers=(0, 1, 3),
        regularization_grid=(0.01, 0.1),
        seed=7,
        maximum_iterations=1000,
        random_control_repeats=3,
    )

    assert summary["state"] == "complete"
    assert [row["representation_index"] for row in summary["layers"]] == [0, 1, 3]
    assert all(
        row["test"]["balanced_accuracy"] >= 0.5 for row in summary["layers"]
    )
    assert all(
        row["random_label_controls"]["repeats"] == 3
        and row["random_label_controls"][
            "maximum_absolute_train_label_correlation"
        ]
        == 0.0
        for row in summary["layers"]
    )
    weights = np.load(output / "probes.npz", allow_pickle=False)
    assert weights["coefficients"].shape == (3, 8)
    assert weights["scaler_means"].shape == (3, 8)
    assert (output / "results.json").is_file()


def test_compare_probe_results_requires_same_examples_and_layers(
    tmp_path: Path,
) -> None:
    activation_root = tmp_path / "activations"
    probe_root = tmp_path / "probes"
    for model_key, signal in (("base", 0.7), ("sft", 1.4)):
        activations = _model_activations(activation_root, model_key, signal)
        train_active_goal_probe_pilot(
            activations,
            probe_root / model_key,
            model_key=model_key,
            selected_layers=(0, 1, 3),
            regularization_grid=(0.01, 0.1),
            seed=7,
            maximum_iterations=1000,
            random_control_repeats=3,
        )

    summary = compare_active_goal_probe_pilot(
        probe_root,
        tmp_path / "comparison.json",
        tmp_path / "report.md",
    )

    assert summary["state"] == "complete"
    assert len(summary["layers"]) == 3
    assert summary["quality_gate"]["same_test_examples"] is True
    assert "random_control_means_near_chance" in summary["quality_gate"]
    assert "SFT − base" in (tmp_path / "report.md").read_text()


def test_train_and_compare_full_probe_layers(tmp_path: Path) -> None:
    activation_root = tmp_path / "activations"
    probe_root = tmp_path / "probes"
    matched = _matched_test_manifest(tmp_path / "matched.jsonl")
    for model_key, signal in (("base", 0.7), ("sft", 1.4)):
        activations = _model_activations(activation_root, model_key, signal)
        for layer in range(4):
            summary = train_active_goal_probe_full_layer(
                activations,
                probe_root / model_key / f"layer-{layer:02d}",
                matched,
                model_key=model_key,
                layer=layer,
                regularization_grid=(0.1,),
                seed=7,
                maximum_iterations=1000,
                random_control_repeats=3,
            )
            assert summary["counts"]["matched_test"] == 40
            assert summary["representation_index"] == layer
            assert summary["evaluation"][
                "random_label_controls_matched_test"
            ]["repeats"] == 3

    comparison = compare_active_goal_probe_full(
        probe_root,
        tmp_path / "comparison.json",
        tmp_path / "full-report.md",
    )

    assert comparison["representation_count"] == 4
    assert len(comparison["layers"]) == 4
    assert comparison["quality_gate"]["all_representations_present"] is True
    assert "natural test" in (tmp_path / "full-report.md").read_text()

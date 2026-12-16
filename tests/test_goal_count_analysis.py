"""Tests for goal-count probe uncertainty analysis and plotting."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from infoview_data.goal_count_analysis import analyze_goal_count_probe_full


def _balanced_accuracy(labels: np.ndarray, predictions: np.ndarray) -> float:
    recalls = [
        (predictions[labels == label] == label).mean() for label in (0, 1, 2)
    ]
    return round(float(sum(recalls) / 3), 6)


def test_goal_count_analysis_writes_intervals_and_plot(tmp_path: Path) -> None:
    rows = [
        {
            "example_id": f"example-{index}",
            "parent_id": f"parent-{index // 3}",
            "split": "test",
            "source_kind": "positive",
            "prompt_tokens": 10 + index % 2,
            "label": index % 3,
        }
        for index in range(18)
    ]
    manifest = tmp_path / "test_manifest.jsonl"
    manifest.write_text("".join(json.dumps(row) + "\n" for row in rows))
    ordered = sorted(rows, key=lambda row: (row["prompt_tokens"], row["example_id"]))
    labels = np.asarray([row["label"] for row in ordered], dtype=np.int8)
    matched = np.ones(len(labels), dtype=bool)
    predictions = {
        "base": [np.zeros(len(labels), dtype=np.int8), labels.copy()],
        "sft": [np.zeros(len(labels), dtype=np.int8), labels.copy()],
    }
    predictions["base"][1][0] = 1
    probe_root = tmp_path / "probes"
    for model_key in ("base", "sft"):
        for layer in range(2):
            directory = probe_root / model_key / f"layer-{layer:02d}"
            directory.mkdir(parents=True)
            np.savez_compressed(
                directory / "probe.npz",
                test_labels=labels,
                test_predictions=predictions[model_key][layer],
                matched_test_mask=matched,
            )
    comparison_layers = []
    for layer in range(2):
        base_score = _balanced_accuracy(labels, predictions["base"][layer])
        sft_score = _balanced_accuracy(labels, predictions["sft"][layer])
        values = {
            "base_balanced_accuracy": base_score,
            "sft_balanced_accuracy": sft_score,
            "difference": round(sft_score - base_score, 6),
        }
        comparison_layers.append(
            {
                "representation_index": layer,
                "representation_name": (
                    "embedding" if layer == 0 else "transformer_layer_1"
                ),
                "natural_test": values,
                "matched_test": values,
            }
        )
    comparison = {
        "state": "complete",
        "representation_count": 2,
        "layers": comparison_layers,
        "quality_gate": {"random_control_means_near_chance": True},
    }
    comparison_file = tmp_path / "comparison.json"
    comparison_file.write_text(json.dumps(comparison))

    summary = analyze_goal_count_probe_full(
        probe_root,
        comparison_file,
        manifest,
        tmp_path / "analysis.json",
        tmp_path / "analysis.csv",
        tmp_path / "analysis.md",
        tmp_path / "analysis.svg",
        repetitions=100,
        seed=5,
    )

    assert summary["state"] == "complete"
    assert summary["counts"]["test_parents"] == 6
    assert len(summary["layers"]) == 2
    assert len(summary["layers"][1]["natural_test"]["difference_ci_95"]) == 2
    assert (tmp_path / "analysis.csv").read_text().count("\n") == 5
    assert (tmp_path / "analysis.svg").read_text().startswith("<svg")
    assert "goal-count" in (tmp_path / "analysis.md").read_text()

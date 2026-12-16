"""Tests for the four-way transition-outcome probing pipeline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from infoview_data.shards import _sha256_file
from infoview_data.token_audit import format_prompt
from infoview_data.transition_outcome_probe import (
    OUTCOME_NAMES,
    compare_transition_outcome_probes,
    extract_transition_outcome_activations,
    prepare_transition_outcome_probe,
    train_transition_outcome_probe_layer,
    validate_transition_outcome_activations,
)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def _results_fixture(path: Path) -> list[dict]:
    rows = []
    labels = ("error", "unchanged", "changed_open", "closed", "error")
    for split in ("train", "validation", "test"):
        checkpoint_id = f"{split}-checkpoint"
        for rank, label in enumerate(labels, start=1):
            code = f"theorem {split}_{rank} : True := by\n  tactic_{rank}"
            rows.append(
                {
                    "proposal_id": f"{split}-{rank}",
                    "parent_id": f"{split}-parent",
                    "checkpoint_id": checkpoint_id,
                    "split": split,
                    "candidate_source": "fixture",
                    "phase": "middle",
                    "rank": rank,
                    "tactic": f"tactic_{rank}",
                    "attempted_code": code,
                    "attempted_source_sha256": hashlib.sha256(
                        code.encode()
                    ).hexdigest(),
                    "system_error": None,
                    "outcome": {"outcome_label": label},
                }
            )
    _write_jsonl(path, rows)
    return rows


def test_prepare_transition_probe_preserves_every_natural_example(
    tmp_path: Path,
) -> None:
    results_file = tmp_path / "results.jsonl"
    rows = _results_fixture(results_file)
    manifests = tmp_path / "manifests"
    summary = prepare_transition_outcome_probe(
        results_file,
        manifests,
        tmp_path / "summary.json",
        tmp_path / "report.md",
        tokenizer_name="fake-tokenizer",
        token_length_fn=lambda prompts: [len(prompt) for prompt in prompts],
    )

    assert sum(values["records"] for values in summary["splits"].values()) == len(
        rows
    )
    assert summary["splits"]["test"]["labels"] == {
        "error": 2,
        "unchanged": 1,
        "changed_open": 1,
        "closed": 1,
    }
    assert summary["quality_gate"]["proof_disjoint_splits"] is True
    assert "Known limitation" in (tmp_path / "report.md").read_text()


class _FakeRuntime:
    def __init__(self, model_name: str, device: str):
        self.metadata = {
            "requested_model": model_name,
            "device": device,
            "representation_count": 3,
            "transformer_layers": 2,
            "hidden_size": 4,
            "saved_dtype": "float16",
            "representations": [
                {"index": 0, "kind": "embedding"},
                {"index": 1, "kind": "transformer_layer"},
                {"index": 2, "kind": "transformer_layer"},
            ],
            "position": "final_nonpadding_prompt_token",
        }

    def extract(self, prompts: list[str]):
        lengths = [len(prompt) for prompt in prompts]
        values = np.zeros((len(prompts), 3, 4), dtype=np.float16)
        for row, length in enumerate(lengths):
            values[row, :, :] = length
        return values, lengths


def test_transition_activation_extraction_and_validation(tmp_path: Path) -> None:
    results_file = tmp_path / "results.jsonl"
    _results_fixture(results_file)
    manifests = tmp_path / "manifests"
    prepare_transition_outcome_probe(
        results_file,
        manifests,
        tmp_path / "plan.json",
        tmp_path / "plan.md",
        tokenizer_name="fake",
        token_length_fn=lambda prompts: [len(prompt) for prompt in prompts],
    )
    activation_root = tmp_path / "activations"
    for model_key in ("base", "sft"):
        for split in ("train", "validation", "test"):
            state = extract_transition_outcome_activations(
                manifests / f"{split}_manifest.jsonl",
                activation_root / model_key / split,
                results_file=results_file,
                model_name=f"fake-{model_key}",
                model_key=model_key,
                batch_size=2,
                shard_size=3,
                device="cpu",
                runtime_factory=_FakeRuntime,
            )
            assert state["activation_shape"] == [5, 3, 4]

    summary = validate_transition_outcome_activations(
        activation_root,
        tmp_path / "validation.json",
        tmp_path / "validation.md",
    )
    assert all(summary["quality_gate"].values())
    assert summary["splits"]["test"]["labels"]["unchanged"] == 1


def _classifier_fixture(
    root: Path,
    manifests: Path,
    model_key: str,
    signal: float,
) -> Path:
    model_root = root / model_key
    for split, count in (("train", 80), ("validation", 40), ("test", 40)):
        labels = np.asarray([index % 4 for index in range(count)], dtype=np.int64)
        rng = np.random.default_rng(
            {"train": 10, "validation": 11, "test": 12}[split]
        )
        activations = rng.normal(size=(count, 3, 10)).astype(np.float16)
        for layer in range(3):
            for row, label in enumerate(labels):
                activations[row, layer, label] += signal * (layer + 1)
        directory = model_root / split
        directory.mkdir(parents=True)
        activation_file = directory / "shard-00000.npy"
        np.save(activation_file, activations, allow_pickle=False)
        metadata = []
        manifest = []
        for index, label in enumerate(labels):
            common = {
                "example_id": f"{split}-{index}",
                "parent_id": f"{split}-parent-{index // 5}",
                "checkpoint_id": f"{split}-checkpoint-{index // 5}",
                "split": split,
                "source_kind": "fixture",
                "row_index": index,
                "input_sha256": f"{index:064x}",
                "prompt_tokens": 10 + index % 5,
                "label": int(label),
                "label_name": OUTCOME_NAMES[label],
            }
            manifest.append(common)
            metadata.append(
                {**common, "activation_row": index, "activation_shard": 0}
            )
        metadata_file = directory / "shard-00000.jsonl"
        _write_jsonl(metadata_file, metadata)
        state = {
            "state": "complete",
            "signature": {"model_key": model_key},
            "model": {
                "requested_model": f"fake-{model_key}",
                "representation_count": 3,
                "hidden_size": 10,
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
        if not (manifests / f"{split}_manifest.jsonl").exists():
            _write_jsonl(manifests / f"{split}_manifest.jsonl", manifest)
    return model_root


def test_train_and_compare_transition_outcome_layers(tmp_path: Path) -> None:
    activations = tmp_path / "activations"
    manifests = tmp_path / "manifests"
    probes = tmp_path / "probes"
    for model_key, signal in (("base", 0.3), ("sft", 1.0)):
        model_root = _classifier_fixture(
            activations, manifests, model_key, signal
        )
        for layer in range(3):
            summary = train_transition_outcome_probe_layer(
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
            assert summary["evaluation"]["natural_test"]["count"] == 40
            assert len(
                summary["evaluation"]["natural_test"]["recall_by_class"]
            ) == 4

    comparison = compare_transition_outcome_probes(
        probes,
        tmp_path / "comparison.json",
        tmp_path / "results.md",
    )
    assert comparison["representation_count"] == 3
    assert len(comparison["layers"]) == 3
    assert comparison["test_support"] == {
        "error": 10,
        "unchanged": 10,
        "changed_open": 10,
        "closed": 10,
    }
    assert "chance is 25%" in (tmp_path / "results.md").read_text().lower()

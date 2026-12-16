"""Tests for resumable active-goal representation extraction."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from infoview_data.probe_activations import (
    extract_active_goal_probe_activations,
    validate_active_goal_probe_pilot_activations,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _fixture_split(root: Path, split: str) -> Path:
    data = []
    indexes = []
    manifest = []
    for row_index, length in enumerate((4, 1, 3, 2)):
        active = row_index % 2 == 0
        input_text = "x" * length
        example_id = f"{split}-{row_index}"
        data.append(
            {
                "input": input_text,
                "target": (
                    "<GOALS>\n<GOAL>\n⊢ True\n</GOAL>\n</GOALS>"
                    if active
                    else "<NO_GOALS>"
                ),
            }
        )
        indexes.append(
            {
                "example_id": example_id,
                "parent_id": f"{split}-parent-{row_index}",
                "source_kind": "positive" if row_index < 2 else "reprover",
                "split": split,
            }
        )
        manifest_row = {
            "schema_version": "1.0.0",
            "example_id": example_id,
            "parent_id": f"{split}-parent-{row_index}",
            "source_kind": "positive" if row_index < 2 else "reprover",
            "split": split,
            "row_index": row_index,
            "input_sha256": hashlib.sha256(input_text.encode()).hexdigest(),
            "prompt_tokens": length,
            "label": int(active),
            "label_name": "active_goals" if active else "no_active_goals",
        }
        if split == "validation":
            manifest_row["fold"] = row_index % 2
        manifest.append(manifest_row)
    _write_jsonl(root / "data" / f"{split}.jsonl", data)
    _write_jsonl(root / "index" / f"{split}.index.jsonl", indexes)
    manifest_file = root / f"pilot_{split}.jsonl"
    _write_jsonl(manifest_file, manifest)
    return manifest_file


class _FakeRuntime:
    def __init__(self, model_name: str, device: str):
        self.metadata = {
            "requested_model": model_name,
            "device": device,
            "saved_dtype": "float16",
            "transformer_layers": 3,
            "representation_count": 4,
            "hidden_size": 3,
            "representations": [
                {"index": 0, "kind": "embedding"},
                {"index": 1, "kind": "transformer_layer"},
                {"index": 2, "kind": "transformer_layer"},
                {"index": 3, "kind": "transformer_layer"},
            ],
            "position": "final_nonpadding_prompt_token",
        }

    def extract(self, prompts: list[str]):
        lengths = [prompt.count("x") for prompt in prompts]
        result = np.zeros((len(prompts), 4, 3), dtype=np.float16)
        for row, length in enumerate(lengths):
            for layer in range(4):
                result[row, layer, :] = length + layer
        return result, lengths


def test_probe_activation_extraction_is_sharded_verified_and_resumable(
    tmp_path: Path,
) -> None:
    manifest = _fixture_split(tmp_path, "validation")
    output = tmp_path / "activations"
    state = extract_active_goal_probe_activations(
        manifest,
        output,
        model_name="fake-base",
        model_key="base",
        dataset_directory=tmp_path / "data",
        index_directory=tmp_path / "index",
        batch_size=1,
        shard_size=2,
        device="cpu",
        runtime_factory=_FakeRuntime,
    )

    assert state["state"] == "complete"
    assert state["activation_shape"] == [4, 4, 3]
    assert len(state["shards"]) == 2
    first = np.load(output / "shard-00000.npy", allow_pickle=False)
    assert first.shape == (2, 4, 3)
    metadata = [
        json.loads(line)
        for line in (output / "shard-00000.jsonl").read_text().splitlines()
    ]
    assert [row["prompt_tokens"] for row in metadata] == [1, 2]
    assert all("input" not in row and "target" not in row for row in metadata)

    def _must_not_reload(_model: str, _device: str):
        raise AssertionError("A completed extraction should resume without loading")

    resumed = extract_active_goal_probe_activations(
        manifest,
        output,
        model_name="fake-base",
        model_key="base",
        dataset_directory=tmp_path / "data",
        index_directory=tmp_path / "index",
        runtime_factory=_must_not_reload,
    )
    assert resumed == state


def test_probe_activation_validation_aligns_base_and_sft(tmp_path: Path) -> None:
    manifests = {
        split: _fixture_split(tmp_path, split)
        for split in ("validation", "test")
    }
    root = tmp_path / "pilot"
    for model_key, model_name in (("base", "fake-base"), ("sft", "fake-sft")):
        for split, manifest in manifests.items():
            extract_active_goal_probe_activations(
                manifest,
                root / model_key / split,
                model_name=model_name,
                model_key=model_key,
                dataset_directory=tmp_path / "data",
                index_directory=tmp_path / "index",
                batch_size=2,
                shard_size=2,
                device="cpu",
                runtime_factory=_FakeRuntime,
            )

    summary = validate_active_goal_probe_pilot_activations(
        root,
        tmp_path / "validation.json",
        tmp_path / "report.md",
    )

    assert summary["quality_gate"] == {
        "all_complete": True,
        "example_order_identical": True,
        "labels_identical": True,
        "input_hashes_identical": True,
        "shapes_compatible": True,
    }
    assert summary["splits"]["validation"]["records"] == 4
    assert "Every extraction complete" in (tmp_path / "report.md").read_text()


def test_probe_activation_extraction_rejects_input_hash_mismatch(
    tmp_path: Path,
) -> None:
    manifest = _fixture_split(tmp_path, "test")
    rows = [json.loads(line) for line in manifest.read_text().splitlines()]
    rows[0]["input_sha256"] = "0" * 64
    _write_jsonl(manifest, rows)

    with pytest.raises(ValueError, match="Input hash mismatch"):
        extract_active_goal_probe_activations(
            manifest,
            tmp_path / "activations",
            model_name="fake-base",
            model_key="base",
            dataset_directory=tmp_path / "data",
            index_directory=tmp_path / "index",
            device="cpu",
            runtime_factory=_FakeRuntime,
        )


def test_probe_activation_extraction_rejects_tokenizer_length_mismatch(
    tmp_path: Path,
) -> None:
    manifest = _fixture_split(tmp_path, "test")

    class _WrongLengthRuntime(_FakeRuntime):
        def extract(self, prompts: list[str]):
            activations, lengths = super().extract(prompts)
            return activations, [length + 1 for length in lengths]

    with pytest.raises(ValueError, match="Tokenizer length mismatch"):
        extract_active_goal_probe_activations(
            manifest,
            tmp_path / "activations",
            model_name="fake-base",
            model_key="base",
            dataset_directory=tmp_path / "data",
            index_directory=tmp_path / "index",
            device="cpu",
            runtime_factory=_WrongLengthRuntime,
        )

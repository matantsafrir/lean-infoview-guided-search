"""Tests for the full-weight SFT smoke-data boundary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from infoview_data.sft import (
    _model_record,
    _training_argument_values,
    encode_sft_record,
    prepare_sft_sample,
    prepare_sft_stress_sample,
)
from infoview_data.shards import _sha256_file
from infoview_data.token_audit import format_prompt


class _ByteTokenizer:
    eos_token_id = 1

    def __call__(self, text, *, add_special_tokens):
        assert add_special_tokens is False
        return {"input_ids": list(text.encode())}


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_sft_encoding_masks_prompt_and_learns_target_plus_eos() -> None:
    tokenizer = _ByteTokenizer()
    record = {"input": "by", "target": "<NO_GOALS>"}

    encoded = encode_sft_record(record, tokenizer, 100)

    prompt_length = len(format_prompt("by").encode())
    assert encoded["labels"][:prompt_length] == [-100] * prompt_length
    assert encoded["labels"][prompt_length:] == (
        list("<NO_GOALS>".encode()) + [tokenizer.eos_token_id]
    )
    assert encoded["input_ids"][prompt_length:] == encoded["labels"][prompt_length:]


def test_sft_uses_current_fractional_warmup_argument(tmp_path: Path) -> None:
    args = argparse.Namespace(
        max_steps=100,
        num_train_epochs=1.0,
        gradient_accumulation_steps=8,
        learning_rate=2e-5,
        seed=1729,
        validation=None,
        logging_steps=5,
        save_steps=0,
        eval_steps=0,
        save_total_limit=3,
        load_best_model_at_end=False,
    )

    values = _training_argument_values(args, tmp_path)

    assert values["warmup_steps"] == 0.05
    assert "warmup_ratio" not in values
    assert values["save_strategy"] == "no"
    assert values["eval_strategy"] == "no"


def test_full_sft_configuration_saves_and_evaluates_together(tmp_path: Path) -> None:
    args = argparse.Namespace(
        max_steps=-1,
        num_train_epochs=3.0,
        gradient_accumulation_steps=8,
        learning_rate=2e-5,
        seed=1729,
        validation=tmp_path / "validation.jsonl",
        logging_steps=25,
        save_steps=1000,
        eval_steps=1000,
        save_total_limit=3,
        load_best_model_at_end=True,
    )

    values = _training_argument_values(args, tmp_path)

    assert values["num_train_epochs"] == 3.0
    assert values["save_strategy"] == values["eval_strategy"] == "steps"
    assert values["save_steps"] == values["eval_steps"] == 1000
    assert values["metric_for_best_model"] == "eval_loss"
    assert values["greater_is_better"] is False


def test_model_record_removes_all_metadata() -> None:
    record = {
        "input": "theorem demo : True := by",
        "target": "<NO_GOALS>",
        "example_id": "hidden",
        "source_kind": "positive",
    }

    assert _model_record(record) == {
        "input": "theorem demo : True := by",
        "target": "<NO_GOALS>",
    }


def test_sft_sample_contains_only_training_pairs_and_separate_index(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    index_dir = tmp_path / "index"
    records = [
        {"input": f"theorem demo{n} : True := by", "target": "<NO_GOALS>"}
        for n in range(12)
    ]
    indexes = [
        {
            "example_id": f"example-{n}",
            "parent_id": f"parent-{n}",
            "source_kind": "positive" if n % 2 == 0 else "reprover",
            "split": "train",
        }
        for n in range(12)
    ]
    _write_jsonl(data_dir / "train.jsonl", records)
    _write_jsonl(index_dir / "train.index.jsonl", indexes)
    output = tmp_path / "sample.jsonl"
    output_index = tmp_path / "sample.index.jsonl"

    summary = prepare_sft_sample(
        data_dir,
        index_dir,
        output,
        output_index,
        tmp_path / "summary.json",
        count=6,
        max_sequence_length=200,
        seed="fixed",
        tokenizer_loader=lambda _name: _ByteTokenizer(),
    )

    sample = _read(output)
    sample_index = _read(output_index)
    assert len(sample) == len(sample_index) == 6
    assert all(set(record) == {"input", "target"} for record in sample)
    assert all(record["split"] == "train" for record in sample_index)
    assert all("example_id" not in record for record in sample)
    assert summary["counts"]["records"] == 6


def test_stress_sample_selects_audited_longest_training_examples(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    index_dir = tmp_path / "index"
    records = [
        {"input": f"theorem demo{n} : True := by", "target": "<NO_GOALS>"}
        for n in range(6)
    ]
    indexes = [
        {
            "example_id": f"example-{n}",
            "parent_id": f"parent-{n}",
            "source_kind": "positive",
            "split": "train",
        }
        for n in range(6)
    ]
    data_file = data_dir / "train.jsonl"
    index_file = index_dir / "train.index.jsonl"
    _write_jsonl(data_file, records)
    _write_jsonl(index_file, indexes)
    audit_file = tmp_path / "audit.json"
    audit_file.write_text(
        json.dumps(
            {
                "artifacts": {
                    "train": {
                        "dataset_sha256": _sha256_file(data_file),
                        "index_sha256": _sha256_file(index_file),
                    }
                },
                "longest_examples": [
                    {
                        "example_id": f"example-{n}",
                        "split": "train",
                        "combined_tokens": 100 - n,
                    }
                    for n in range(6)
                ],
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "stress.jsonl"
    output_index = tmp_path / "stress.index.jsonl"

    summary = prepare_sft_stress_sample(
        data_dir,
        index_dir,
        audit_file,
        output,
        output_index,
        tmp_path / "stress-summary.json",
        count=4,
        max_sequence_length=128,
    )

    assert _read(output) == records[:4]
    assert [item["example_id"] for item in _read(output_index)] == [
        "example-0",
        "example-1",
        "example-2",
        "example-3",
    ]
    assert summary["combined_tokens"] == {"minimum": 97, "maximum": 100}

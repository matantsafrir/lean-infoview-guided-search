"""Tests for model-tokenizer length auditing."""

from __future__ import annotations

import json
from pathlib import Path

from infoview_data.token_audit import (
    PROMPT_SEPARATOR,
    audit_tokenization,
    format_prompt,
)


class _CharacterTokenizer:
    eos_token_id = 1
    eos_token = "<EOS>"
    model_max_length = 32768
    init_kwargs = {"_commit_hash": "test-revision"}

    def __call__(self, texts, *, add_special_tokens, truncation):
        assert add_special_tokens is False
        assert truncation is False
        return {"input_ids": [list(text.encode()) for text in texts]}


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def test_prompt_format_does_not_include_the_target() -> None:
    prompt = format_prompt("theorem demo : True := by")

    assert prompt == "theorem demo : True := by" + PROMPT_SEPARATOR
    assert "<GOALS>" not in prompt


def test_audit_counts_prompt_target_and_eos_separately(tmp_path: Path) -> None:
    data = tmp_path / "data"
    index = tmp_path / "index"
    for split in ("train", "validation", "test"):
        _write_jsonl(
            data / f"{split}.jsonl",
            [{"input": "by", "target": "<NO_GOALS>"}],
        )
        _write_jsonl(
            index / f"{split}.index.jsonl",
            [
                {
                    "example_id": f"{split}-1",
                    "source_kind": "positive",
                    "split": split,
                }
            ],
        )

    summary = audit_tokenization(
        data,
        index,
        tmp_path / "summary.json",
        tmp_path / "report.md",
        tokenizer_loader=lambda _name: _CharacterTokenizer(),
        batch_size=2,
    )

    prompt_length = len(format_prompt("by").encode())
    target_length = len("<NO_GOALS>".encode()) + 1
    assert summary["counts"] == {
        "records": 3,
        "train": 1,
        "validation": 1,
        "test": 1,
    }
    assert summary["overall"]["prompt"]["p100"] == prompt_length
    assert summary["overall"]["target_with_eos"]["p100"] == target_length
    assert summary["overall"]["combined"]["p100"] == (
        prompt_length + target_length
    )
    assert len(summary["longest_examples"]) == 3
    assert (tmp_path / "summary.json").is_file()
    assert (tmp_path / "report.md").is_file()

"""Audit model-facing sequence lengths for a chosen tokenizer."""

from __future__ import annotations

from collections import Counter
import heapq
import json
from pathlib import Path
from typing import Any, Callable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file


DEFAULT_TOKENIZER_MODEL = "Qwen/Qwen2.5-Coder-3B"
DEFAULT_FINAL_DATASET = PROJECT_ROOT / "data" / "processed" / "final"
DEFAULT_FINAL_INDEX = PROJECT_ROOT / "data" / "intermediate" / "final_dataset"
DEFAULT_TOKEN_AUDIT_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "tokenization_audit"
)
DEFAULT_TOKEN_AUDIT_SUMMARY = (
    DEFAULT_TOKEN_AUDIT_DIRECTORY / "qwen2_5_coder_3b.json"
)
DEFAULT_TOKEN_AUDIT_REPORT = (
    PROJECT_ROOT / "reports" / "qwen2_5_coder_3b_tokenization.md"
)
PROMPT_SEPARATOR = "\n\n<INFOVIEW>\n"
SPLITS = ("train", "validation", "test")
THRESHOLDS = (1024, 2048, 4096, 8192, 16384, 32768)


def format_prompt(input_text: str) -> str:
    """Create the inference-time prompt without exposing the target."""
    return input_text + PROMPT_SEPARATOR


def _distribution(values: list[int]) -> dict[str, float | int]:
    if not values:
        return {"count": 0}
    ordered = sorted(values)

    def percentile(percent: int) -> int:
        return ordered[round((len(ordered) - 1) * percent / 100)]

    return {
        "count": len(ordered),
        "mean": round(sum(ordered) / len(ordered), 3),
        "p0": ordered[0],
        "p50": percentile(50),
        "p90": percentile(90),
        "p95": percentile(95),
        "p99": percentile(99),
        "p100": ordered[-1],
    }


def _read_batch(stream, batch_size: int):
    batch = []
    for line in stream:
        if not line.strip():
            continue
        batch.append(json.loads(line))
        if len(batch) == batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


def _token_lengths(tokenizer: Any, texts: list[str]) -> list[int]:
    encoded = tokenizer(texts, add_special_tokens=False, truncation=False)
    return [len(token_ids) for token_ids in encoded["input_ids"]]


def _render_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Qwen2.5-Coder-3B tokenization audit",
        "",
        f"Tokenizer: `{summary['tokenizer']['requested_model']}`.",
        "",
        "Training format:",
        "",
        "```text",
        "{Lean code}",
        "",
        "<INFOVIEW>",
        "{Infoview target}<EOS>",
        "```",
        "",
        "The loss will be applied only to the Infoview target and EOS token, "
        "not to the Lean-code prompt.",
        "",
        "## Overall lengths",
        "",
        "| Portion | Median | p90 | p95 | p99 | Maximum |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, label in (
        ("prompt", "Prompt"),
        ("target_with_eos", "Target + EOS"),
        ("combined", "Combined"),
    ):
        values = summary["overall"][key]
        lines.append(
            f"| {label} | {values['p50']:,} | {values['p90']:,} | "
            f"{values['p95']:,} | {values['p99']:,} | {values['p100']:,} |"
        )
    lines.extend(
        [
            "",
            "## Combined-length coverage",
            "",
            "| Limit | Fits | Exceeds | Coverage |",
            "|---:|---:|---:|---:|",
        ]
    )
    total = summary["counts"]["records"]
    for threshold in summary["thresholds"]:
        exceeds = summary["overall"]["combined_exceeds"][str(threshold)]
        fits = total - exceeds
        lines.append(
            f"| {threshold:,} | {fits:,} | {exceeds:,} | "
            f"{fits / total:.2%} |"
        )
    lines.extend(["", "## Longest examples", ""])
    for record in summary["longest_examples"]:
        lines.append(
            f"- `{record['example_id']}` ({record['split']}): "
            f"{record['combined_tokens']:,} tokens"
        )
    return "\n".join(lines) + "\n"


def audit_tokenization(
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    summary_file: Path = DEFAULT_TOKEN_AUDIT_SUMMARY,
    report_file: Path = DEFAULT_TOKEN_AUDIT_REPORT,
    *,
    model_name: str = DEFAULT_TOKENIZER_MODEL,
    batch_size: int = 512,
    tokenizer_loader: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Tokenize every final example and report practical sequence limits."""
    if batch_size <= 0:
        raise ValueError("Batch size must be positive")
    if tokenizer_loader is None:
        try:
            from transformers import AutoTokenizer
        except ImportError as error:
            raise RuntimeError(
                "Install the tokenizer dependency with "
                "`pip install -e '.[tokenizer]'`"
            ) from error
        tokenizer_loader = AutoTokenizer.from_pretrained
    tokenizer = tokenizer_loader(model_name)
    if tokenizer.eos_token_id is None:
        raise ValueError("The selected tokenizer has no EOS token")

    all_lengths = {"prompt": [], "target_with_eos": [], "combined": []}
    split_lengths = {
        split: {"prompt": [], "target_with_eos": [], "combined": []}
        for split in SPLITS
    }
    longest: list[tuple[int, str, dict[str, Any]]] = []
    counts = Counter()

    for split in SPLITS:
        dataset_file = dataset_directory / f"{split}.jsonl"
        index_file = index_directory / f"{split}.index.jsonl"
        if not dataset_file.is_file() or not index_file.is_file():
            raise ValueError(f"Missing final dataset or index for {split}")
        with dataset_file.open(encoding="utf-8") as data_stream, index_file.open(
            encoding="utf-8"
        ) as index_stream:
            data_batches = _read_batch(data_stream, batch_size)
            index_batches = _read_batch(index_stream, batch_size)
            for records, indexes in zip(data_batches, index_batches, strict=True):
                if len(records) != len(indexes):
                    raise ValueError(f"Dataset/index length mismatch in {split}")
                prompts = [format_prompt(record["input"]) for record in records]
                targets = [record["target"] for record in records]
                prompt_lengths = _token_lengths(tokenizer, prompts)
                target_lengths = [
                    length + 1 for length in _token_lengths(tokenizer, targets)
                ]
                for index, prompt_length, target_length in zip(
                    indexes, prompt_lengths, target_lengths, strict=True
                ):
                    combined = prompt_length + target_length
                    values = {
                        "prompt": prompt_length,
                        "target_with_eos": target_length,
                        "combined": combined,
                    }
                    for key, value in values.items():
                        all_lengths[key].append(value)
                        split_lengths[split][key].append(value)
                    counts["records"] += 1
                    counts[split] += 1
                    item = (
                        combined,
                        index["example_id"],
                        {
                            "example_id": index["example_id"],
                            "source_kind": index["source_kind"],
                            "split": split,
                            "prompt_tokens": prompt_length,
                            "target_with_eos_tokens": target_length,
                            "combined_tokens": combined,
                        },
                    )
                    if len(longest) < 20:
                        heapq.heappush(longest, item)
                    elif item[:2] > longest[0][:2]:
                        heapq.heapreplace(longest, item)

    combined_exceeds = {
        str(threshold): sum(
            length > threshold for length in all_lengths["combined"]
        )
        for threshold in THRESHOLDS
    }
    summary = {
        "schema_version": "1.0.0",
        "state": "complete",
        "tokenizer": {
            "requested_model": model_name,
            "class": type(tokenizer).__name__,
            "model_max_length": tokenizer.model_max_length,
            "eos_token": tokenizer.eos_token,
            "eos_token_id": tokenizer.eos_token_id,
            "resolved_revision": tokenizer.init_kwargs.get("_commit_hash"),
        },
        "format": {
            "prompt_separator": PROMPT_SEPARATOR,
            "loss_on_prompt": False,
            "target_terminated_with_eos": True,
        },
        "counts": dict(counts),
        "thresholds": list(THRESHOLDS),
        "overall": {
            **{key: _distribution(value) for key, value in all_lengths.items()},
            "combined_exceeds": combined_exceeds,
        },
        "splits": {
            split: {
                key: _distribution(value)
                for key, value in split_lengths[split].items()
            }
            for split in SPLITS
        },
        "longest_examples": [
            item[2] for item in sorted(longest, reverse=True)
        ],
        "artifacts": {
            split: {
                "dataset_sha256": _sha256_file(
                    dataset_directory / f"{split}.jsonl"
                ),
                "index_sha256": _sha256_file(
                    index_directory / f"{split}.index.jsonl"
                ),
            }
            for split in SPLITS
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(summary))
    return summary

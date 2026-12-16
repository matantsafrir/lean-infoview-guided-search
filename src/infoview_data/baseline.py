"""Prepare, generate, and score a reproducible pretrained-model baseline."""

from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Callable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file
from infoview_data.token_audit import (
    DEFAULT_FINAL_DATASET,
    DEFAULT_FINAL_INDEX,
    DEFAULT_TOKENIZER_MODEL,
    format_prompt,
)


BASELINE_SCHEMA_VERSION = "1.0.0"
DEFAULT_BASELINE_SEED = "qwen2.5-coder-3b-pretrained-baseline-v1"
DEFAULT_BASELINE_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "qwen_pretrained_baseline"
)
DEFAULT_BASELINE_SAMPLE = DEFAULT_BASELINE_DIRECTORY / "sample.jsonl"
DEFAULT_BASELINE_SAMPLE_SUMMARY = DEFAULT_BASELINE_DIRECTORY / "sample_summary.json"
DEFAULT_BASELINE_PREDICTIONS = DEFAULT_BASELINE_DIRECTORY / "predictions.jsonl"
DEFAULT_BASELINE_SUMMARY = DEFAULT_BASELINE_DIRECTORY / "summary.json"
DEFAULT_BASELINE_REPORT = PROJECT_ROOT / "reports" / "qwen_pretrained_baseline.md"
DEFAULT_BASELINE_PURPOSE = "pretrained_before_sft_baseline"
DEFAULT_BASELINE_TITLE = "Qwen2.5-Coder-3B pretrained baseline"
DEFAULT_BASELINE_COUNT = 200
DEFAULT_MAX_NEW_TOKENS = 1024
DEFAULT_BASELINE_BATCH_SIZE = 4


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
    value = "".join(
        json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
        for record in records
    )
    _atomic_write_text(path.expanduser().resolve(), value)


def _selection_key(example_id: str, seed: str) -> str:
    return hashlib.sha256(f"{seed}\0{example_id}".encode()).hexdigest()


def prepare_baseline_sample(
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    output_file: Path = DEFAULT_BASELINE_SAMPLE,
    summary_file: Path = DEFAULT_BASELINE_SAMPLE_SUMMARY,
    *,
    count: int = DEFAULT_BASELINE_COUNT,
    seed: str = DEFAULT_BASELINE_SEED,
) -> dict[str, Any]:
    """Freeze an order-independent uniform sample from validation only."""
    if count <= 0:
        raise ValueError("Baseline sample size must be positive")
    dataset_file = dataset_directory / "validation.jsonl"
    index_file = index_directory / "validation.index.jsonl"
    records = _read_jsonl(dataset_file)
    indexes = _read_jsonl(index_file)
    if len(records) != len(indexes):
        raise ValueError("Validation dataset and index have different lengths")
    if count > len(records):
        raise ValueError("Baseline sample exceeds validation size")

    candidates = []
    for record, index in zip(records, indexes, strict=True):
        if set(record) != {"input", "target"}:
            raise ValueError("Unexpected model-facing fields")
        if index["split"] != "validation":
            raise ValueError("Baseline sampling may use validation only")
        candidates.append(
            (
                _selection_key(index["example_id"], seed),
                {
                    "schema_version": BASELINE_SCHEMA_VERSION,
                    "example_id": index["example_id"],
                    "parent_id": index["parent_id"],
                    "source_kind": index["source_kind"],
                    "input": record["input"],
                    "target": record["target"],
                },
            )
        )
    candidates.sort(key=lambda item: item[0])
    selected = [item[1] for item in candidates[:count]]
    _write_jsonl(output_file, selected)
    source_counts = Counter(record["source_kind"] for record in selected)
    summary = {
        "schema_version": BASELINE_SCHEMA_VERSION,
        "state": "complete",
        "selection": {
            "method": "smallest_seeded_sha256",
            "seed": seed,
            "split": "validation",
            "count": count,
        },
        "counts": {
            "records": len(selected),
            "parents": len({record["parent_id"] for record in selected}),
            "source_kinds": dict(sorted(source_counts.items())),
        },
        "source": {
            "dataset_file": str(dataset_file),
            "dataset_sha256": _sha256_file(dataset_file),
            "index_file": str(index_file),
            "index_sha256": _sha256_file(index_file),
        },
        "output": {
            "file": str(output_file),
            "sha256": _sha256_file(output_file),
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    return summary


def _default_generator(
    prompts: list[str],
    model_name: str,
    batch_size: int,
    max_new_tokens: int,
    progress: Callable[[str], None] | None,
    persist_batch: Callable[[list[dict[str, Any]], dict[str, Any]], None],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as error:
        raise RuntimeError(
            "Install baseline dependencies with `pip install -e '.[baseline]'`"
        ) from error
    if not torch.cuda.is_available():
        raise RuntimeError("The Qwen baseline requires a CUDA GPU")
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    if tokenizer.eos_token_id is None:
        raise ValueError("The model tokenizer has no EOS token")
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        dtype=torch.bfloat16,
    ).to("cuda")
    model.eval()
    metadata = {
        "requested_model": model_name,
        "resolved_revision": getattr(model.config, "_commit_hash", None),
        "torch_version": torch.__version__,
        "device": torch.cuda.get_device_name(0),
        "dtype": "bfloat16",
    }
    generated_records = []
    for offset in range(0, len(prompts), batch_size):
        prompt_batch = prompts[offset : offset + batch_size]
        encoded = tokenizer(
            prompt_batch,
            return_tensors="pt",
            padding=True,
            add_special_tokens=False,
        ).to("cuda")
        prompt_width = encoded["input_ids"].shape[1]
        with torch.inference_mode():
            output = model.generate(
                **encoded,
                do_sample=False,
                max_new_tokens=max_new_tokens,
                eos_token_id=tokenizer.eos_token_id,
                pad_token_id=tokenizer.pad_token_id,
                stop_strings=["</DIAGNOSTICS>", "<NO_DIAGNOSTICS>"],
                tokenizer=tokenizer,
            )
        generated_batch = []
        for sequence in output[:, prompt_width:]:
            token_ids = sequence.tolist()
            if tokenizer.eos_token_id in token_ids:
                end = token_ids.index(tokenizer.eos_token_id) + 1
                effective_token_ids = token_ids[:end]
                reached_token_limit = False
            else:
                effective_token_ids = token_ids
                reached_token_limit = len(token_ids) >= max_new_tokens
            prediction = tokenizer.decode(
                effective_token_ids, skip_special_tokens=True
            ).strip()
            generated_batch.append(
                {
                    "prediction": prediction,
                    "generated_tokens": len(effective_token_ids),
                    "reached_token_limit": reached_token_limit,
                }
            )
        generated_records.extend(generated_batch)
        persist_batch(generated_batch, metadata)
        if progress is not None:
            progress(
                f"Generated {min(offset + batch_size, len(prompts))}/"
                f"{len(prompts)} baseline predictions"
            )
    return generated_records, metadata


def generate_baseline_predictions(
    sample_file: Path = DEFAULT_BASELINE_SAMPLE,
    output_file: Path = DEFAULT_BASELINE_PREDICTIONS,
    *,
    model_name: str = DEFAULT_TOKENIZER_MODEL,
    batch_size: int = DEFAULT_BASELINE_BATCH_SIZE,
    max_new_tokens: int = DEFAULT_MAX_NEW_TOKENS,
    generator: Callable[..., tuple[list[dict[str, Any]], dict[str, Any]]] | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Generate deterministic predictions while preserving partial progress."""
    if batch_size <= 0 or max_new_tokens <= 0:
        raise ValueError("Batch size and generation limit must be positive")
    samples = _read_jsonl(sample_file)
    existing = _read_jsonl(output_file) if output_file.is_file() else []
    expected_prefix = [sample["example_id"] for sample in samples[: len(existing)]]
    if [record.get("example_id") for record in existing] != expected_prefix:
        raise ValueError("Existing baseline predictions are not a sample prefix")
    if any(
        record.get("model", {}).get("requested_model") != model_name
        or record.get("generation", {}).get("max_new_tokens") != max_new_tokens
        for record in existing
    ):
        raise ValueError("Existing predictions use different model settings")
    remaining = samples[len(existing) :]
    if not remaining:
        return {
            "records": len(existing),
            "resumed": len(existing),
            "output": str(output_file),
        }
    generate = generator or _default_generator
    persisted = list(existing)
    persisted_new_count = 0

    def persist_batch(
        generated_batch: list[dict[str, Any]], model_metadata: dict[str, Any]
    ) -> None:
        nonlocal persisted_new_count
        start = persisted_new_count
        sample_batch = remaining[start : start + len(generated_batch)]
        if len(sample_batch) != len(generated_batch):
            raise ValueError("Generator persisted too many baseline predictions")
        for sample, prediction in zip(sample_batch, generated_batch, strict=True):
            persisted.append(
                {
                    "schema_version": BASELINE_SCHEMA_VERSION,
                    "example_id": sample["example_id"],
                    "prediction": prediction["prediction"],
                    "generated_tokens": prediction["generated_tokens"],
                    "reached_token_limit": prediction["reached_token_limit"],
                    "model": model_metadata,
                    "generation": {
                        "method": "greedy",
                        "batch_size": batch_size,
                        "max_new_tokens": max_new_tokens,
                    },
                }
            )
        persisted_new_count += len(generated_batch)
        _write_jsonl(output_file, persisted)

    generated, _model_metadata = generate(
        [format_prompt(record["input"]) for record in remaining],
        model_name,
        batch_size,
        max_new_tokens,
        progress,
        persist_batch,
    )
    if len(generated) != len(remaining):
        raise ValueError("Generator returned the wrong prediction count")
    if persisted_new_count != len(remaining):
        raise ValueError("Generator did not persist every baseline prediction")
    return {
        "records": len(persisted),
        "resumed": len(existing),
        "output": str(output_file),
    }


def _goal_state(value: str) -> str | None:
    if value.startswith("<NO_GOALS>"):
        return "no_goals"
    if value.startswith("<GOALS>"):
        return "goals"
    return None


def _diagnostic_state(value: str) -> str | None:
    if "<NO_DIAGNOSTICS>" in value:
        return "no_diagnostics"
    if "<DIAGNOSTICS>" in value:
        return "diagnostics"
    return None


def _valid_infoview_format(value: str) -> bool:
    """Check the tagged format in linear time, without regex backtracking."""
    position = 0
    if value.startswith("<NO_GOALS>\n"):
        position = len("<NO_GOALS>\n")
    elif value.startswith("<GOALS>\n"):
        position = len("<GOALS>\n")
        goal_count = 0
        while value.startswith("<GOAL>\n", position):
            body_start = position + len("<GOAL>\n")
            body_end = value.find("\n</GOAL>\n", body_start)
            if body_end < 0:
                return False
            position = body_end + len("\n</GOAL>\n")
            goal_count += 1
        if goal_count == 0 or not value.startswith("</GOALS>\n", position):
            return False
        position += len("</GOALS>\n")
    else:
        return False

    if value[position:] == "<NO_DIAGNOSTICS>":
        return True
    if not value.startswith("<DIAGNOSTICS>\n", position):
        return False
    position += len("<DIAGNOSTICS>\n")
    diagnostic_count = 0
    opening = '<DIAGNOSTIC severity="'
    while value.startswith(opening, position):
        severity_start = position + len(opening)
        severity_end = value.find('\">\n', severity_start)
        if severity_end <= severity_start:
            return False
        body_start = severity_end + len('\">\n')
        body_end = value.find("\n</DIAGNOSTIC>\n", body_start)
        if body_end < 0:
            return False
        position = body_end + len("\n</DIAGNOSTIC>\n")
        diagnostic_count += 1
    return diagnostic_count > 0 and value[position:] == "</DIAGNOSTICS>"


def _goal_blocks(value: str) -> list[str]:
    return re.findall(r"<GOAL>\n(.*?)\n</GOAL>", value, re.DOTALL)


def _diagnostic_blocks(value: str) -> list[tuple[str, str]]:
    return re.findall(
        r'<DIAGNOSTIC severity="([^"]+)">\n(.*?)\n</DIAGNOSTIC>',
        value,
        re.DOTALL,
    )


def _score_pair(
    target: str,
    prediction: str,
    compute_character_similarity: bool = True,
) -> dict[str, Any]:
    scores = {
        "exact_match": prediction == target,
        "valid_infoview_format": _valid_infoview_format(prediction),
        "goal_state_correct": _goal_state(prediction) == _goal_state(target),
        "goal_blocks_exact": _goal_blocks(prediction) == _goal_blocks(target),
        "diagnostic_state_correct": (
            _diagnostic_state(prediction) == _diagnostic_state(target)
        ),
        "diagnostic_blocks_exact": (
            _diagnostic_blocks(prediction) == _diagnostic_blocks(target)
        ),
    }
    scores["character_similarity"] = (
        SequenceMatcher(None, target, prediction, autojunk=False).ratio()
        if compute_character_similarity
        else None
    )
    return scores


def _score_pair_arguments(arguments: tuple[str, str, bool]) -> dict[str, Any]:
    """Multiprocessing-compatible wrapper for exact scoring semantics."""
    return _score_pair(*arguments)


def _aggregate_scores(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {"count": 0}
    boolean_fields = (
        "exact_match",
        "valid_infoview_format",
        "goal_state_correct",
        "goal_blocks_exact",
        "diagnostic_state_correct",
        "diagnostic_blocks_exact",
    )
    similarities = [
        record["scores"]["character_similarity"]
        for record in records
        if record["scores"]["character_similarity"] is not None
    ]
    return {
        "count": len(records),
        **{
            field: round(
                sum(record["scores"][field] for record in records) / len(records),
                6,
            )
            for field in boolean_fields
        },
        "mean_character_similarity": (
            round(sum(similarities) / len(similarities), 6)
            if similarities
            else None
        ),
    }


def _render_report(summary: dict[str, Any], results: list[dict[str, Any]]) -> str:
    metrics = summary["metrics"]
    lines = [
        f"# {summary['title']}",
        "",
        f"Evaluated **{metrics['count']:,}** {summary['split']} examples.",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| Exact target match | {metrics['exact_match']:.2%} |",
        f"| Valid Infoview format | {metrics['valid_infoview_format']:.2%} |",
        f"| Correct goals/no-goals state | {metrics['goal_state_correct']:.2%} |",
        f"| Exact goal blocks | {metrics['goal_blocks_exact']:.2%} |",
        f"| Correct diagnostics/no-diagnostics state | "
        f"{metrics['diagnostic_state_correct']:.2%} |",
        f"| Exact diagnostic blocks | {metrics['diagnostic_blocks_exact']:.2%} |",
        (
            f"| Mean character similarity | "
            f"{metrics['mean_character_similarity']:.2%} |"
            if metrics["mean_character_similarity"] is not None
            else "| Mean character similarity | Not computed |"
        ),
        "",
        f"Generation-limit hits: **{summary['generation_limit_hits']:,}**.",
        "",
        "## Representative predictions",
    ]
    chosen = results[:3]
    for number, record in enumerate(chosen, start=1):
        lines.extend(
            [
                "",
                f"### Example {number}: `{record['example_id']}`",
                "",
                "Prediction:",
                "",
                "```text",
                record["prediction"][:2000],
                "```",
                "",
                "Reference:",
                "",
                "```text",
                record["target"][:2000],
                "```",
            ]
        )
    return "\n".join(lines) + "\n"


def evaluate_baseline_predictions(
    sample_file: Path = DEFAULT_BASELINE_SAMPLE,
    predictions_file: Path = DEFAULT_BASELINE_PREDICTIONS,
    summary_file: Path = DEFAULT_BASELINE_SUMMARY,
    report_file: Path = DEFAULT_BASELINE_REPORT,
    *,
    purpose: str = DEFAULT_BASELINE_PURPOSE,
    title: str = DEFAULT_BASELINE_TITLE,
    split: str = "validation",
    workers: int = 1,
    compute_character_similarity: bool = True,
) -> dict[str, Any]:
    """Score predictions from the explicitly named data split."""
    if split not in {"validation", "test"}:
        raise ValueError("Prediction evaluation split must be validation or test")
    if workers <= 0:
        raise ValueError("Prediction evaluation workers must be positive")
    samples = _read_jsonl(sample_file)
    predictions = _read_jsonl(predictions_file)
    if len(samples) != len(predictions):
        raise ValueError("Baseline predictions are incomplete")
    for sample, prediction in zip(samples, predictions, strict=True):
        if sample["example_id"] != prediction["example_id"]:
            raise ValueError("Baseline prediction order differs from its sample")
    pairs = [
        (
            sample["target"],
            prediction["prediction"],
            compute_character_similarity,
        )
        for sample, prediction in zip(samples, predictions, strict=True)
    ]
    if workers == 1:
        scores = [_score_pair_arguments(pair) for pair in pairs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            scores = list(
                executor.map(_score_pair_arguments, pairs, chunksize=32)
            )
    results = []
    for sample, prediction, score in zip(
        samples, predictions, scores, strict=True
    ):
        results.append(
            {
                "example_id": sample["example_id"],
                "source_kind": sample["source_kind"],
                "target": sample["target"],
                "prediction": prediction["prediction"],
                "scores": score,
            }
        )
    by_source = defaultdict(list)
    for result in results:
        by_source[result["source_kind"]].append(result)
    summary = {
        "schema_version": BASELINE_SCHEMA_VERSION,
        "state": "complete",
        "purpose": purpose,
        "title": title,
        "split": split,
        "metrics": _aggregate_scores(results),
        "metrics_by_source_kind": {
            source: _aggregate_scores(items)
            for source, items in sorted(by_source.items())
        },
        "generation_limit_hits": sum(
            prediction["reached_token_limit"] for prediction in predictions
        ),
        "model": predictions[0]["model"] if predictions else None,
        "generation": predictions[0]["generation"] if predictions else None,
        "scoring_workers": workers,
        "character_similarity_computed": compute_character_similarity,
        "artifacts": {
            "sample_sha256": _sha256_file(sample_file),
            "predictions_sha256": _sha256_file(predictions_file),
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(
        report_file.expanduser().resolve(), _render_report(summary, results)
    )
    return summary

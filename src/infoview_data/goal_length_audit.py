"""Measure whether input length predicts the presence of active Lean goals."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from itertools import zip_longest
import json
import math
from pathlib import Path
from typing import Any, Callable, Iterable

from infoview_data.annotations import derive_active_goal_label
from infoview_data.extract import PROJECT_ROOT
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file
from infoview_data.token_audit import (
    DEFAULT_FINAL_DATASET,
    DEFAULT_FINAL_INDEX,
    DEFAULT_TOKENIZER_MODEL,
    format_prompt,
)


DEFAULT_GOAL_LENGTH_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "active_goal_length_audit"
)
DEFAULT_GOAL_LENGTH_RECORDS = DEFAULT_GOAL_LENGTH_DIRECTORY / "records.jsonl"
DEFAULT_GOAL_LENGTH_SUMMARY = DEFAULT_GOAL_LENGTH_DIRECTORY / "summary.json"
DEFAULT_GOAL_LENGTH_REPORT = PROJECT_ROOT / "reports" / "active_goal_length_audit.md"
SPLITS = ("train", "validation", "test")


@dataclass(frozen=True)
class Observation:
    example_id: str
    parent_id: str
    split: str
    source_kind: str
    prompt_tokens: int
    active_goals: bool


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _paired_records(
    dataset_file: Path,
    index_file: Path,
) -> Iterable[tuple[dict[str, Any], dict[str, Any]]]:
    missing = object()
    for line_number, (record, index) in enumerate(
        zip_longest(_jsonl(dataset_file), _jsonl(index_file), fillvalue=missing),
        start=1,
    ):
        if record is missing or index is missing:
            raise ValueError(
                f"Dataset/index length mismatch near record {line_number} "
                f"for {dataset_file.stem}"
            )
        yield record, index


def _distribution(values: list[int]) -> dict[str, float | int]:
    if not values:
        return {"count": 0}
    ordered = sorted(values)

    def percentile(percent: int) -> int:
        return ordered[round((len(ordered) - 1) * percent / 100)]

    mean = sum(ordered) / len(ordered)
    variance = sum((value - mean) ** 2 for value in ordered) / len(ordered)
    return {
        "count": len(ordered),
        "mean": round(mean, 3),
        "standard_deviation": round(math.sqrt(variance), 3),
        "p0": ordered[0],
        "p10": percentile(10),
        "p25": percentile(25),
        "p50": percentile(50),
        "p75": percentile(75),
        "p90": percentile(90),
        "p100": ordered[-1],
    }


def _point_biserial(rows: list[Observation]) -> float | None:
    if not rows:
        return None
    xs = [row.prompt_tokens for row in rows]
    ys = [int(row.active_goals) for row in rows]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    variance_x = sum((value - mean_x) ** 2 for value in xs)
    variance_y = sum((value - mean_y) ** 2 for value in ys)
    if variance_x == 0 or variance_y == 0:
        return None
    covariance = sum(
        (x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)
    )
    return round(covariance / math.sqrt(variance_x * variance_y), 6)


def _classification_metrics(
    rows: list[Observation],
    predictions: Iterable[bool],
) -> dict[str, float | int]:
    counts = Counter()
    for row, prediction in zip(rows, predictions, strict=True):
        if row.active_goals and prediction:
            counts["true_positive"] += 1
        elif row.active_goals:
            counts["false_negative"] += 1
        elif prediction:
            counts["false_positive"] += 1
        else:
            counts["true_negative"] += 1
    positive = counts["true_positive"] + counts["false_negative"]
    negative = counts["true_negative"] + counts["false_positive"]
    total = positive + negative
    true_positive_rate = counts["true_positive"] / positive if positive else 0.0
    true_negative_rate = counts["true_negative"] / negative if negative else 0.0
    return {
        "count": total,
        "accuracy": round(
            (counts["true_positive"] + counts["true_negative"]) / total, 6
        ) if total else 0.0,
        "balanced_accuracy": round(
            (true_positive_rate + true_negative_rate) / 2, 6
        ),
        "true_positive_rate": round(true_positive_rate, 6),
        "true_negative_rate": round(true_negative_rate, 6),
        **dict(counts),
    }


def _predict_length_rule(
    rows: list[Observation],
    *,
    direction: str,
    threshold: int,
) -> list[bool]:
    if direction == "shorter_is_active":
        return [row.prompt_tokens <= threshold for row in rows]
    if direction == "longer_is_active":
        return [row.prompt_tokens > threshold for row in rows]
    raise ValueError(f"Unknown length-rule direction: {direction}")


def _best_length_rule(rows: list[Observation]) -> dict[str, Any]:
    if not rows:
        raise ValueError("Cannot fit a length rule without observations")
    grouped: dict[int, Counter] = defaultdict(Counter)
    totals = Counter()
    for row in rows:
        label = "active" if row.active_goals else "no_goals"
        grouped[row.prompt_tokens][label] += 1
        totals[label] += 1
    if not totals["active"] or not totals["no_goals"]:
        raise ValueError("Length rule requires both goal-status classes")

    below = Counter()
    candidates: list[dict[str, Any]] = []
    thresholds = [min(grouped) - 1, *sorted(grouped)]
    for threshold in thresholds:
        if threshold in grouped:
            below.update(grouped[threshold])
        shorter_tpr = below["active"] / totals["active"]
        shorter_tnr = (totals["no_goals"] - below["no_goals"]) / totals["no_goals"]
        longer_tpr = (totals["active"] - below["active"]) / totals["active"]
        longer_tnr = below["no_goals"] / totals["no_goals"]
        candidates.extend(
            [
                {
                    "direction": "shorter_is_active",
                    "threshold": threshold,
                    "balanced_accuracy": (shorter_tpr + shorter_tnr) / 2,
                },
                {
                    "direction": "longer_is_active",
                    "threshold": threshold,
                    "balanced_accuracy": (longer_tpr + longer_tnr) / 2,
                },
            ]
        )
    best = max(
        candidates,
        key=lambda item: (
            item["balanced_accuracy"],
            item["direction"] == "shorter_is_active",
            -item["threshold"],
        ),
    )
    return {
        "direction": best["direction"],
        "threshold_tokens": best["threshold"],
        "fitted_on": "train",
    }


def _quantile_boundaries(values: list[int], bin_count: int) -> list[int]:
    if bin_count < 2:
        raise ValueError("At least two length bins are required")
    if not values:
        raise ValueError("Cannot construct bins from an empty training set")
    ordered = sorted(values)
    boundaries = {
        ordered[round((len(ordered) - 1) * index / bin_count)]
        for index in range(1, bin_count)
    }
    return sorted(boundaries)


def _bin_label(index: int, boundaries: list[int]) -> str:
    if not boundaries:
        return "all lengths"
    if index == 0:
        return f"≤ {boundaries[0]}"
    if index == len(boundaries):
        return f"> {boundaries[-1]}"
    return f"{boundaries[index - 1] + 1}–{boundaries[index]}"


def _binned(rows: list[Observation], boundaries: list[int]) -> list[dict[str, Any]]:
    counts = [Counter() for _ in range(len(boundaries) + 1)]
    for row in rows:
        index = bisect_left(boundaries, row.prompt_tokens)
        counts[index]["active" if row.active_goals else "no_goals"] += 1
    result = []
    for index, values in enumerate(counts):
        total = values["active"] + values["no_goals"]
        matched_per_class = min(values["active"], values["no_goals"])
        result.append(
            {
                "index": index,
                "range": _bin_label(index, boundaries),
                "active": values["active"],
                "no_goals": values["no_goals"],
                "records": total,
                "active_rate": round(values["active"] / total, 6) if total else None,
                "matched_records": 2 * matched_per_class,
            }
        )
    return result


def _group_summary(rows: list[Observation]) -> dict[str, Any]:
    active = [row.prompt_tokens for row in rows if row.active_goals]
    no_goals = [row.prompt_tokens for row in rows if not row.active_goals]
    return {
        "records": len(rows),
        "active": len(active),
        "no_goals": len(no_goals),
        "active_rate": round(len(active) / len(rows), 6) if rows else None,
        "point_biserial_correlation": _point_biserial(rows),
        "prompt_tokens": {
            "active": _distribution(active),
            "no_goals": _distribution(no_goals),
        },
    }


def _matched_capacity(
    rows: list[Observation],
    boundaries: list[int],
    *,
    match_source: bool,
) -> dict[str, float | int]:
    cells: dict[tuple[int, str], Counter] = defaultdict(Counter)
    for row in rows:
        bin_index = bisect_left(boundaries, row.prompt_tokens)
        source = row.source_kind if match_source else "all"
        cells[(bin_index, source)][
            "active" if row.active_goals else "no_goals"
        ] += 1
    per_class = sum(
        min(values["active"], values["no_goals"])
        for values in cells.values()
    )
    matched = 2 * per_class
    return {
        "available_records": len(rows),
        "matched_records": matched,
        "records_per_class": per_class,
        "retention": round(matched / len(rows), 6) if rows else 0.0,
    }


def _percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def _render_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Active goals versus input length",
        "",
        "This audit asks whether the length of the Lean input is a shortcut for "
        "predicting whether any active goals remain.",
        "",
        "An example is labeled **active** when its Lean-supplied target begins "
        "with `<GOALS>`, and **no goals** when it begins with `<NO_GOALS>`. "
        "Length is measured in Qwen prompt tokens, including the constant "
        "`<INFOVIEW>` prompt separator.",
        "",
        "## Class balance",
        "",
        "| Split | Examples | Active | No goals | Active rate |",
        "|---|---:|---:|---:|---:|",
    ]
    for split in SPLITS:
        values = summary["splits"][split]["all"]
        lines.append(
            f"| {split} | {values['records']:,} | {values['active']:,} | "
            f"{values['no_goals']:,} | {_percent(values['active_rate'])} |"
        )
    lines.extend(
        [
            "",
            "## Length distributions",
            "",
            "| Split | Source | Status | Count | Median | p25 | p75 | p90 | Mean |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for split in SPLITS:
        for source, values in summary["splits"][split].items():
            for status, label in (("active", "Active"), ("no_goals", "No goals")):
                distribution = values["prompt_tokens"][status]
                if not distribution["count"]:
                    continue
                lines.append(
                    f"| {split} | {source} | {label} | "
                    f"{distribution['count']:,} | {distribution['p50']:,} | "
                    f"{distribution['p25']:,} | {distribution['p75']:,} | "
                    f"{distribution['p90']:,} | {distribution['mean']:,.1f} |"
                )
    lines.extend(
        [
            "",
            "## Correlation",
            "",
            "The correlation uses `active = 1`. A negative value means shorter "
            "inputs are more likely to have active goals; zero means no linear "
            "relationship.",
            "",
            "| Split | All | Positive Mathlib | ReProver |",
            "|---|---:|---:|---:|",
        ]
    )
    for split in SPLITS:
        groups = summary["splits"][split]
        values = []
        for source in ("all", "positive", "reprover"):
            correlation = groups.get(source, {}).get("point_biserial_correlation")
            values.append("—" if correlation is None else f"{correlation:.3f}")
        lines.append(f"| {split} | " + " | ".join(values) + " |")

    rule = summary["length_only_control"]["rule"]
    readable_rule = (
        f"predict active at or below {rule['threshold_tokens']:,} tokens"
        if rule["direction"] == "shorter_is_active"
        else f"predict active above {rule['threshold_tokens']:,} tokens"
    )
    lines.extend(
        [
            "",
            "## Length-only control",
            "",
            f"The best single-threshold rule fitted on training data is: "
            f"**{readable_rule}**.",
            "",
            "Balanced accuracy is the average accuracy on the two classes; "
            "50% is chance.",
            "",
            "| Split | Accuracy | Balanced accuracy |",
            "|---|---:|---:|",
        ]
    )
    for split in SPLITS:
        metrics = summary["length_only_control"]["metrics"][split]["all"]
        lines.append(
            f"| {split} | {_percent(metrics['accuracy'])} | "
            f"{_percent(metrics['balanced_accuracy'])} |"
        )

    lines.extend(
        [
            "",
            "## Length bins",
            "",
            "The bin boundaries are fixed from training-data quantiles and then "
            "applied unchanged to validation and test.",
        ]
    )
    for split in SPLITS:
        lines.extend(
            [
                "",
                f"### {split.capitalize()}",
                "",
                "| Prompt tokens | Active | No goals | Active rate | "
                "Length-matched records |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for row in summary["bins"][split]:
            lines.append(
                f"| {row['range']} | {row['active']:,} | "
                f"{row['no_goals']:,} | {_percent(row['active_rate'])} | "
                f"{row['matched_records']:,} |"
            )

    lines.extend(
        [
            "",
            "## Capacity of a matched probe dataset",
            "",
            "These counts show how many existing examples could be retained "
            "while taking equal active/no-goal counts inside each length bin. "
            "The stricter column also matches the source type.",
            "",
            "| Split | Length matched | Length + source matched |",
            "|---|---:|---:|",
        ]
    )
    for split in SPLITS:
        capacity = summary["matched_capacity"][split]
        length = capacity["length_only"]
        source = capacity["length_and_source"]
        lines.append(
            f"| {split} | {length['matched_records']:,} "
            f"({_percent(length['retention'])}) | "
            f"{source['matched_records']:,} ({_percent(source['retention'])}) |"
        )
    lines.extend(
        [
            "",
            "## How to read this audit",
            "",
            "- If the active rates vary greatly across length bins and the "
            "length-only balanced accuracy is well above 50%, length is a useful "
            "shortcut.",
            "- The matched-capacity table tells us how much data can be used in "
            "a probe experiment without allowing class-specific length "
            "distributions.",
            "- This audit measures correlation. It does not by itself show that "
            "the language model actually uses length.",
        ]
    )
    return "\n".join(lines) + "\n"


def audit_active_goal_length(
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    records_file: Path = DEFAULT_GOAL_LENGTH_RECORDS,
    summary_file: Path = DEFAULT_GOAL_LENGTH_SUMMARY,
    report_file: Path = DEFAULT_GOAL_LENGTH_REPORT,
    *,
    model_name: str = DEFAULT_TOKENIZER_MODEL,
    batch_size: int = 512,
    bin_count: int = 10,
    tokenizer_loader: Callable[[str], Any] | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Audit goal status against model-token input length for every final record."""
    if batch_size <= 0:
        raise ValueError("Batch size must be positive")
    if bin_count < 2:
        raise ValueError("At least two length bins are required")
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
    observations: list[Observation] = []
    artifact_hashes = {}

    for split in SPLITS:
        dataset_file = dataset_directory / f"{split}.jsonl"
        index_file = index_directory / f"{split}.index.jsonl"
        if not dataset_file.is_file() or not index_file.is_file():
            raise ValueError(f"Missing final dataset or index for {split}")
        artifact_hashes[split] = {
            "dataset_sha256": _sha256_file(dataset_file),
            "index_sha256": _sha256_file(index_file),
        }
        batch_records: list[dict[str, Any]] = []
        batch_indexes: list[dict[str, Any]] = []

        def flush() -> None:
            if not batch_records:
                return
            prompts = [format_prompt(record["input"]) for record in batch_records]
            encoded = tokenizer(
                prompts,
                add_special_tokens=False,
                truncation=False,
            )
            lengths = [len(token_ids) for token_ids in encoded["input_ids"]]
            for record, index, length in zip(
                batch_records, batch_indexes, lengths, strict=True
            ):
                if index.get("split", split) != split:
                    raise ValueError("Index split does not match its dataset file")
                observations.append(
                    Observation(
                        example_id=index["example_id"],
                        parent_id=index["parent_id"],
                        split=split,
                        source_kind=index["source_kind"],
                        prompt_tokens=length,
                        active_goals=derive_active_goal_label(record["target"]),
                    )
                )
            batch_records.clear()
            batch_indexes.clear()

        for record, index in _paired_records(dataset_file, index_file):
            batch_records.append(record)
            batch_indexes.append(index)
            if len(batch_records) == batch_size:
                flush()
        flush()
        if progress is not None:
            count = sum(row.split == split for row in observations)
            progress(f"Tokenized {split}: {count} examples")

    split_rows = {
        split: [row for row in observations if row.split == split]
        for split in SPLITS
    }
    boundaries = _quantile_boundaries(
        [row.prompt_tokens for row in split_rows["train"]], bin_count
    )
    sources = sorted({row.source_kind for row in observations})
    split_summaries = {}
    for split, rows in split_rows.items():
        split_summaries[split] = {"all": _group_summary(rows)}
        for source in sources:
            split_summaries[split][source] = _group_summary(
                [row for row in rows if row.source_kind == source]
            )

    rule = _best_length_rule(split_rows["train"])
    control_metrics = {}
    for split, rows in split_rows.items():
        control_metrics[split] = {}
        for source in ("all", *sources):
            subset = rows if source == "all" else [
                row for row in rows if row.source_kind == source
            ]
            control_metrics[split][source] = _classification_metrics(
                subset,
                _predict_length_rule(
                    subset,
                    direction=rule["direction"],
                    threshold=rule["threshold_tokens"],
                ),
            )

    records_text = "".join(
        json.dumps(asdict(row), ensure_ascii=False, sort_keys=True) + "\n"
        for row in observations
    )
    _atomic_write_text(records_file.expanduser().resolve(), records_text)
    summary = {
        "schema_version": "1.0.0",
        "state": "complete",
        "question": "Does Qwen prompt length predict whether active Lean goals remain?",
        "label_definition": {
            "active": "target begins with <GOALS>",
            "no_goals": "target begins with <NO_GOALS>",
        },
        "tokenizer": {
            "requested_model": model_name,
            "class": type(tokenizer).__name__,
            "model_max_length": getattr(tokenizer, "model_max_length", None),
            "resolved_revision": getattr(tokenizer, "init_kwargs", {}).get(
                "_commit_hash"
            ),
            "prompt_separator_included": True,
        },
        "counts": {
            "records": len(observations),
            "sources": dict(Counter(row.source_kind for row in observations)),
        },
        "splits": split_summaries,
        "binning": {
            "requested_bins": bin_count,
            "actual_bins": len(boundaries) + 1,
            "boundaries_from": "train prompt-token quantiles",
            "upper_inclusive_boundaries": boundaries,
        },
        "bins": {
            split: _binned(rows, boundaries) for split, rows in split_rows.items()
        },
        "length_only_control": {
            "rule": rule,
            "metrics": control_metrics,
        },
        "matched_capacity": {
            split: {
                "length_only": _matched_capacity(
                    rows, boundaries, match_source=False
                ),
                "length_and_source": _matched_capacity(
                    rows, boundaries, match_source=True
                ),
            }
            for split, rows in split_rows.items()
        },
        "artifacts": {
            "inputs": artifact_hashes,
            "records": {
                "path": str(records_file.expanduser().resolve()),
                "sha256": _sha256_file(records_file.expanduser().resolve()),
            },
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(summary))
    return summary

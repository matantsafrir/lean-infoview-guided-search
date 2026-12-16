"""Explain where Infoview predictions differ from their references."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from typing import Any

from infoview_data.baseline import _score_pair, _valid_infoview_format
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file


AUDIT_SCHEMA_VERSION = "1.0.0"

_GOAL_PATTERN = re.compile(r"<GOAL>\n(.*?)\n</GOAL>", re.DOTALL)
_DIAGNOSTIC_PATTERN = re.compile(
    r'<DIAGNOSTIC severity="([^"]+)">\n(.*?)\n</DIAGNOSTIC>',
    re.DOTALL,
)

CATEGORY_LABELS = {
    "exact": "Exact",
    "formatting_only": "Formatting only",
    "invalid_output_format": "Invalid or truncated output format",
    "goals_exact_diagnostics_differ": "Goals exact; diagnostics differ",
    "diagnostics_exact_goals_differ": "Diagnostics exact; goals differ",
    "wrong_goals_vs_no_goals": "Wrong goals/no-goals state",
    "wrong_number_of_goals": "Wrong number of goals",
    "wrong_goal_content": "Wrong goal content",
}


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
    _atomic_write_text(
        path.expanduser().resolve(),
        "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            for record in records
        ),
    )


def _goals(value: str) -> list[str]:
    return _GOAL_PATTERN.findall(value)


def _diagnostics(value: str) -> list[tuple[str, str]]:
    return _DIAGNOSTIC_PATTERN.findall(value)


def _goal_state(value: str) -> str:
    if value.startswith("<NO_GOALS>"):
        return "no_goals"
    if value.startswith("<GOALS>"):
        return "goals"
    return "invalid"


def _diagnostic_state(value: str) -> str:
    if "<NO_DIAGNOSTICS>" in value:
        return "no_diagnostics"
    if "<DIAGNOSTICS>" in value:
        return "diagnostics"
    return "invalid"


def _normalize_whitespace(value: str) -> str:
    return " ".join(value.split())


def _split_goal(goal: str) -> tuple[str, str]:
    lines = goal.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("⊢"):
            return "\n".join(lines[:index]), "\n".join(lines[index:])
    return goal, ""


def _active_goal_detail(reference: list[str], prediction: list[str]) -> str | None:
    if not reference or len(reference) != len(prediction):
        return None
    reference_parts = [_split_goal(goal) for goal in reference]
    prediction_parts = [_split_goal(goal) for goal in prediction]
    contexts_match = all(
        _normalize_whitespace(left[0]) == _normalize_whitespace(right[0])
        for left, right in zip(reference_parts, prediction_parts, strict=True)
    )
    targets_match = all(
        _normalize_whitespace(left[1]) == _normalize_whitespace(right[1])
        for left, right in zip(reference_parts, prediction_parts, strict=True)
    )
    if contexts_match and targets_match:
        return "active_goals_match"
    if targets_match:
        return "targets_match_contexts_differ"
    if contexts_match:
        return "contexts_match_targets_differ"
    return "targets_and_contexts_differ"


def _category(reference: str, prediction: str) -> str:
    if prediction == reference:
        return "exact"
    if _normalize_whitespace(prediction) == _normalize_whitespace(reference):
        return "formatting_only"
    if not _valid_infoview_format(prediction):
        return "invalid_output_format"
    reference_goals = _goals(reference)
    prediction_goals = _goals(prediction)
    reference_diagnostics = _diagnostics(reference)
    prediction_diagnostics = _diagnostics(prediction)
    if reference_goals == prediction_goals:
        return "goals_exact_diagnostics_differ"
    if _goal_state(reference) != _goal_state(prediction):
        return "wrong_goals_vs_no_goals"
    if len(reference_goals) != len(prediction_goals):
        return "wrong_number_of_goals"
    if reference_diagnostics == prediction_diagnostics:
        return "diagnostics_exact_goals_differ"
    return "wrong_goal_content"


def _percentage(count: int, total: int) -> float:
    return round(count / total, 6) if total else 0.0


def _group_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    count = len(records)
    return {
        "count": count,
        "exact": sum(record["category"] == "exact" for record in records),
        "exact_rate": _percentage(
            sum(record["category"] == "exact" for record in records), count
        ),
        "exact_goal_blocks": sum(
            record["comparison"]["goal_blocks_exact"] for record in records
        ),
        "correct_goal_state": sum(
            _goal_state(record["target"]) == _goal_state(record["prediction"])
            for record in records
        ),
        "exact_diagnostic_blocks": sum(
            record["comparison"]["diagnostic_blocks_exact"] for record in records
        ),
        "valid_output_format": sum(
            record["scores"]["valid_infoview_format"] for record in records
        ),
        "generation_limit_hits": sum(
            record["generation_limit_hit"] for record in records
        ),
        "categories": dict(
            sorted(Counter(record["category"] for record in records).items())
        ),
    }


def _render_summary_report(summary: dict[str, Any], cases: list[dict[str, Any]]) -> str:
    total = summary["counts"]["records"]
    structural = summary["structural_metrics"]
    lines = [
        f"# {summary['title']}",
        "",
        f"This audit examined all **{total:,}** {summary['split']} predictions, "
        f"including all **{summary['counts']['non_exact']}** non-exact cases.",
        "",
        "## Main results",
        "",
        "| Measure | Count | Rate |",
        "|---|---:|---:|",
        f"| Exact full Infoview | {summary['counts']['exact']} | "
        f"{summary['counts']['exact'] / total:.2%} |",
        f"| Exact goal blocks | {structural['exact_goal_blocks']} | "
        f"{structural['exact_goal_blocks'] / total:.2%} |",
        f"| Correct goals/no-goals state | {structural['correct_goal_state']} | "
        f"{structural['correct_goal_state'] / total:.2%} |",
        f"| Exact diagnostic blocks | {structural['exact_diagnostic_blocks']} | "
        f"{structural['exact_diagnostic_blocks'] / total:.2%} |",
        f"| Exact diagnostic severity sequence | "
        f"{structural['exact_diagnostic_severities']} | "
        f"{structural['exact_diagnostic_severities'] / total:.2%} |",
        f"| Valid output format | {structural['valid_output_format']} | "
        f"{structural['valid_output_format'] / total:.2%} |",
        f"| Generation-limit hits | {summary['generation_limit_hits']} | "
        f"{summary['generation_limit_hits'] / total:.2%} |",
        "",
        "## Mutually exclusive outcome categories",
        "",
        "| Category | Count | Rate |",
        "|---|---:|---:|",
    ]
    for category in CATEGORY_LABELS:
        count = summary["categories"].get(category, 0)
        lines.append(
            f"| {CATEGORY_LABELS[category]} | {count} | {count / total:.2%} |"
        )
    lines.extend(
        [
            "",
            "## Exact match by data source",
            "",
            "| Source | Examples | Exact | Exact goals | Correct goal state | "
            "Exact diagnostics |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for source, values in summary["by_source_kind"].items():
        lines.append(
            f"| {source} | {values['count']} | {values['exact_rate']:.2%} | "
            f"{values['exact_goal_blocks'] / values['count']:.2%} | "
            f"{values['correct_goal_state'] / values['count']:.2%} | "
            f"{values['exact_diagnostic_blocks'] / values['count']:.2%} |"
        )
    lines.extend(
        [
            "",
            "## Results by reference goal state",
            "",
            "| Reference state | Examples | Exact | Exact goals | "
            "Correct goal state |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for state, values in summary["by_target_goal_state"].items():
        lines.append(
            f"| {state.replace('_', ' ')} | {values['count']} | "
            f"{values['exact_rate']:.2%} | "
            f"{values['exact_goal_blocks'] / values['count']:.2%} | "
            f"{values['correct_goal_state'] / values['count']:.2%} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "The model almost always identifies whether Lean still has an active goal, "
            "but reproducing the full state exactly is substantially harder. Among "
            "non-exact active-goal predictions with the correct number of goals, the "
            "most common error is preserving the local context while predicting the "
            "wrong target expression.",
            "",
            "Positive Mathlib snapshots have a higher exact-match rate than "
            "ReProver-generated snapshots. One plausible contributor is that "
            "failed-tactic diagnostics are less regular, but this audit does not "
            "establish the cause of the gap.",
            "",
            "## Active-goal differences",
            "",
            "| Difference | Count |",
            "|---|---:|",
        ]
    )
    if summary["split"] == "validation":
        lines[lines.index("## Active-goal differences"):lines.index("## Active-goal differences")] = [
            "These examples were used for checkpoint selection, so this is a "
            "validation analysis rather than the final performance estimate.",
            "",
        ]
    for label, count in summary["active_goal_details"].items():
        lines.append(f"| {label.replace('_', ' ').title()} | {count} |")
    lines.extend(["", "## Representative non-exact cases"])
    for category in CATEGORY_LABELS:
        if category == "exact":
            continue
        selected = [case for case in cases if case["category"] == category][:2]
        for case in selected:
            lines.extend(
                [
                    "",
                    f"### `{case['example_id']}`",
                    "",
                    f"- Category: {CATEGORY_LABELS[category]}",
                    f"- Source: {case['source_kind']}",
                    (
                        f"- Character similarity: "
                        f"{case['scores']['character_similarity']:.2%}"
                        if case["scores"]["character_similarity"] is not None
                        else "- Character similarity: not computed"
                    ),
                    "",
                    "Reference:",
                    "",
                    "```text",
                    case["target"][:2000],
                    "```",
                    "",
                    "Prediction:",
                    "",
                    "```text",
                    case["prediction"][:2000],
                    "```",
                ]
            )
    return "\n".join(lines) + "\n"


def _render_all_cases(cases: list[dict[str, Any]], split: str) -> str:
    lines = [
        f"# All non-exact Qwen SFT {split} predictions",
        "",
        f"This document contains all **{len(cases)}** non-exact cases.",
    ]
    for number, case in enumerate(cases, start=1):
        lines.extend(
            [
                "",
                f"## {number}. `{case['example_id']}`",
                "",
                f"- Category: {CATEGORY_LABELS[case['category']]}",
                f"- Source: {case['source_kind']}",
                (
                    f"- Character similarity: "
                    f"{case['scores']['character_similarity']:.2%}"
                    if case["scores"]["character_similarity"] is not None
                    else "- Character similarity: not computed"
                ),
                "",
                "Reference:",
                "",
                "```text",
                case["target"],
                "```",
                "",
                "Prediction:",
                "",
                "```text",
                case["prediction"],
                "```",
            ]
        )
    return "\n".join(lines) + "\n"


def audit_predictions(
    sample_file: Path,
    predictions_file: Path,
    summary_file: Path,
    cases_file: Path | None,
    report_file: Path,
    all_cases_report_file: Path | None,
    *,
    split: str = "validation",
    title: str = "Qwen SFT validation error audit",
    compute_character_similarity: bool = True,
) -> dict[str, Any]:
    """Classify every prediction difference in an explicitly named split."""
    if split not in {"validation", "test"}:
        raise ValueError("Prediction audit split must be validation or test")
    samples = _read_jsonl(sample_file)
    predictions = _read_jsonl(predictions_file)
    if len(samples) != len(predictions):
        raise ValueError("Prediction audit inputs have different lengths")

    records = []
    for sample, prediction in zip(samples, predictions, strict=True):
        if sample["example_id"] != prediction["example_id"]:
            raise ValueError("Prediction audit inputs have different orders")
        target = sample["target"]
        predicted = prediction["prediction"]
        target_goals = _goals(target)
        predicted_goals = _goals(predicted)
        target_diagnostics = _diagnostics(target)
        predicted_diagnostics = _diagnostics(predicted)
        records.append(
            {
                "schema_version": AUDIT_SCHEMA_VERSION,
                "example_id": sample["example_id"],
                "parent_id": sample.get("parent_id"),
                "source_kind": sample["source_kind"],
                "category": _category(target, predicted),
                "input": sample.get("input"),
                "target": target,
                "prediction": predicted,
                "generation_limit_hit": bool(
                    prediction.get("reached_token_limit", False)
                ),
                "scores": _score_pair(
                    target,
                    predicted,
                    compute_character_similarity=compute_character_similarity,
                ),
                "comparison": {
                    "target_goal_count": len(target_goals),
                    "predicted_goal_count": len(predicted_goals),
                    "goal_blocks_exact": target_goals == predicted_goals,
                    "diagnostic_blocks_exact": (
                        target_diagnostics == predicted_diagnostics
                    ),
                    "diagnostic_severities_exact": (
                        [severity for severity, _message in target_diagnostics]
                        == [severity for severity, _message in predicted_diagnostics]
                    ),
                    "active_goal_detail": _active_goal_detail(
                        target_goals, predicted_goals
                    ),
                },
            }
        )

    category_counts = Counter(record["category"] for record in records)
    grouped = defaultdict(list)
    for record in records:
        grouped[record["source_kind"]].append(record)
    by_source = {
        source_kind: _group_metrics(source_records)
        for source_kind, source_records in sorted(grouped.items())
    }
    goal_state_groups = defaultdict(list)
    diagnostic_state_groups = defaultdict(list)
    for record in records:
        goal_state_groups[_goal_state(record["target"])].append(record)
        diagnostic_state_groups[_diagnostic_state(record["target"])].append(record)

    active_goal_details = Counter(
        record["comparison"]["active_goal_detail"]
        for record in records
        if record["category"] != "exact"
        and record["comparison"]["active_goal_detail"] is not None
    )
    non_exact = [record for record in records if record["category"] != "exact"]
    summary = {
        "schema_version": AUDIT_SCHEMA_VERSION,
        "state": "complete",
        "split": split,
        "title": title,
        "counts": {
            "records": len(records),
            "exact": category_counts["exact"],
            "non_exact": len(non_exact),
        },
        "categories": {
            category: category_counts.get(category, 0) for category in CATEGORY_LABELS
        },
        "structural_metrics": {
            "exact_goal_blocks": sum(
                record["comparison"]["goal_blocks_exact"] for record in records
            ),
            "correct_goal_state": sum(
                _goal_state(record["target"]) == _goal_state(record["prediction"])
                for record in records
            ),
            "exact_diagnostic_blocks": sum(
                record["comparison"]["diagnostic_blocks_exact"]
                for record in records
            ),
            "exact_diagnostic_severities": sum(
                record["comparison"]["diagnostic_severities_exact"]
                for record in records
            ),
            "valid_output_format": sum(
                record["scores"]["valid_infoview_format"] for record in records
            ),
        },
        "generation_limit_hits": sum(
            record["generation_limit_hit"] for record in records
        ),
        "active_goal_details": dict(sorted(active_goal_details.items())),
        "by_source_kind": by_source,
        "by_target_goal_state": {
            state: _group_metrics(state_records)
            for state, state_records in sorted(goal_state_groups.items())
        },
        "by_target_diagnostic_state": {
            state: _group_metrics(state_records)
            for state, state_records in sorted(diagnostic_state_groups.items())
        },
        "artifacts": {
            "sample_sha256": _sha256_file(sample_file),
            "predictions_sha256": _sha256_file(predictions_file),
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    if cases_file is not None:
        _write_jsonl(cases_file, non_exact)
    _atomic_write_text(
        report_file.expanduser().resolve(), _render_summary_report(summary, records)
    )
    if all_cases_report_file is not None:
        _atomic_write_text(
            all_cases_report_file.expanduser().resolve(),
            _render_all_cases(non_exact, split),
        )
    return summary

"""Audit existing ReProver attempts for four-way tactic-outcome probing.

This is deliberately an analysis step. It derives compact, preliminary labels
from already checked ReProver attempts; it does not rerun Lean and it does not
write model-facing training data.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Iterable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.shards import (
    _atomic_write_json,
    _atomic_write_text,
    _sha256_file,
)


AUDIT_SCHEMA_VERSION = "1.0.0"
DEFAULT_TRANSITION_SOURCE = (
    PROJECT_ROOT / "data" / "intermediate" / "reprover_full"
)
DEFAULT_TRANSITION_AUDIT_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "tactic_outcome_audit"
)
DEFAULT_TRANSITION_AUDIT_RECORDS = (
    DEFAULT_TRANSITION_AUDIT_DIRECTORY / "records.jsonl"
)
DEFAULT_TRANSITION_AUDIT_SUMMARY = (
    DEFAULT_TRANSITION_AUDIT_DIRECTORY / "summary.json"
)
DEFAULT_TRANSITION_AUDIT_REPORT = (
    PROJECT_ROOT / "reports" / "tactic_outcome_audit.md"
)
DEFAULT_TRANSITION_AUDIT_SAMPLES = (
    PROJECT_ROOT / "reports" / "tactic_outcome_audit_samples.md"
)

SPLITS = ("train", "validation", "test")
LABELS = ("error", "unchanged", "changed_open", "closed")
ERROR_CATEGORIES = {
    "invalid_syntax",
    "unknown_name_or_tactic",
    "recognized_tactic_failure",
}
ACCEPTED_OPEN = "accepted_with_open_goals"
ACCEPTED_CLOSED = "accepted_closed_goal"
METAVARIABLE_ID = re.compile(r"\?m\.\d+")


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error
            if not isinstance(value, dict):
                raise ValueError(f"Expected an object in {path}:{line_number}")
            yield value


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    lines = [
        json.dumps(record, ensure_ascii=False, sort_keys=True)
        for record in records
    ]
    _atomic_write_text(path.expanduser().resolve(), "\n".join(lines) + "\n")


def _one_line(value: str | None) -> str | None:
    if value is None:
        return None
    return " ".join(value.split())


def _normalize_expression(value: str | None, *, printer_aliases: bool) -> str | None:
    """Remove known non-semantic instability from Lean pretty-printing."""
    value = _one_line(value)
    if value is None:
        return None
    value = METAVARIABLE_ID.sub("?m", value)
    if printer_aliases:
        # The saved checkpoint Infoview used the Unicode pretty-printer while
        # the attempt evaluator rendered lambdas with ASCII `=>`.
        value = value.replace("↦", "=>")
    return value


def _canonical_goals(
    goals: list[dict[str, Any]],
    *,
    printer_aliases: bool,
) -> tuple[Any, ...]:
    canonical = []
    for goal in goals:
        hypotheses = []
        for hypothesis in goal.get("hypotheses", []):
            hypotheses.append(
                (
                    tuple(hypothesis.get("names", [])),
                    _normalize_expression(
                        hypothesis.get("type"),
                        printer_aliases=printer_aliases,
                    ),
                    _normalize_expression(
                        hypothesis.get("value"),
                        printer_aliases=printer_aliases,
                    ),
                )
            )
        canonical.append(
            (
                _normalize_expression(
                    goal.get("user_name"), printer_aliases=printer_aliases
                ),
                tuple(hypotheses),
                _normalize_expression(
                    goal.get("target"), printer_aliases=printer_aliases
                ),
                _one_line(goal.get("goal_prefix", "⊢ ")),
            )
        )
    return tuple(canonical)


def compare_goal_states(
    before: list[dict[str, Any]],
    after: list[dict[str, Any]],
) -> dict[str, bool]:
    """Compare structured goals under two documented normalization levels."""
    stable_equal = _canonical_goals(
        before, printer_aliases=False
    ) == _canonical_goals(after, printer_aliases=False)
    printer_normalized_equal = _canonical_goals(
        before, printer_aliases=True
    ) == _canonical_goals(after, printer_aliases=True)
    return {
        "stable_equal": stable_equal,
        "printer_normalized_equal": printer_normalized_equal,
        "printer_normalization_required": (
            printer_normalized_equal and not stable_equal
        ),
    }


def _render_goals(goals: list[dict[str, Any]]) -> str:
    if not goals:
        return "<NO_GOALS>"
    rendered = []
    for goal in goals:
        if goal.get("user_name"):
            rendered.append(f"case {goal['user_name']}")
        for hypothesis in goal.get("hypotheses", []):
            names = " ".join(hypothesis.get("names", []))
            value = hypothesis.get("value")
            suffix = f" := {value}" if value is not None else ""
            rendered.append(f"{names} : {hypothesis.get('type', '')}{suffix}")
        rendered.append(
            f"{goal.get('goal_prefix', '⊢ ')}{goal.get('target', '')}"
        )
        rendered.append("")
    return "\n".join(rendered).rstrip()


def _fence(value: str) -> str:
    return f"````text\n{value}\n````"


def _percent(numerator: int, denominator: int) -> str:
    return "—" if denominator == 0 else f"{numerator / denominator:.1%}"


def _counter_dict(counter: Counter[Any]) -> dict[str, int]:
    return {str(key): counter[key] for key in sorted(counter, key=str)}


def _top_tactics(
    counts: Counter[str],
    *,
    limit: int = 20,
) -> list[dict[str, int | str]]:
    return [
        {"tactic": tactic, "count": count}
        for tactic, count in sorted(
            counts.items(), key=lambda item: (-item[1], item[0])
        )[:limit]
    ]


def _sample_key(proposal_id: str) -> str:
    return hashlib.sha256(
        f"tactic-outcome-audit-v1\x1f{proposal_id}".encode()
    ).hexdigest()


def _insertion_mode(checkpoint: dict[str, Any]) -> str:
    if checkpoint.get("cursor", {}).get("token_text") == "by":
        return "after_by"
    separator = checkpoint.get("source", {}).get("continuation_separator", "")
    if "\n" in separator:
        return "line_break"
    return "inline"


def _derive_label(
    checkpoint: dict[str, Any],
    result: dict[str, Any],
) -> tuple[str | None, dict[str, bool] | None, list[str]]:
    issues = []
    before = checkpoint.get("original_lean_output", {}).get("goals", [])
    after = (result.get("lean_output") or {}).get("goals", [])
    category = (result.get("analysis") or {}).get("category")

    if not before:
        issues.append("checkpoint_without_open_goals")
    if result.get("system_error") is not None or category == "system_error":
        return None, None, [*issues, "system_error"]
    if category in ERROR_CATEGORIES:
        return "error", None, issues
    if category == ACCEPTED_CLOSED:
        if after:
            return None, None, [*issues, "closed_category_with_open_goals"]
        return "closed", None, issues
    if category == ACCEPTED_OPEN:
        comparison = compare_goal_states(before, after)
        label = (
            "unchanged"
            if comparison["printer_normalized_equal"]
            else "changed_open"
        )
        return label, comparison, issues
    return None, None, [*issues, "unknown_reprover_category"]


def _render_report(summary: dict[str, Any]) -> str:
    counts = summary["counts"]
    lines = [
        "# ReProver tactic-outcome audit",
        "",
        "This is a non-destructive audit of previously Lean-checked ReProver "
        "proposals. Its four-way labels are preliminary analysis metadata; they "
        "are not model-facing training targets.",
        "",
        "## Overall result",
        "",
        f"- Checkpoints: {counts['checkpoints']:,}",
        f"- Proposals: {counts['results']:,}",
        f"- Parent proofs: {counts['parents']:,}",
        f"- Labeled proposals: {counts['labeled']:,}",
        f"- Audit integrity: **{summary['quality_gate']['state']}**",
        "",
        "| Outcome | Count | Share |",
        "|---|---:|---:|",
    ]
    for label in LABELS:
        value = counts["labels"].get(label, 0)
        lines.append(
            f"| `{label}` | {value:,} | "
            f"{_percent(value, counts['labeled'])} |"
        )
    lines.extend(
        [
            "",
            "`error` combines invalid syntax, unknown names/tactics, and "
            "recognized tactic failures. The original subtype and diagnostic "
            "remain available in the ReProver result.",
            "",
            "## Splits",
            "",
            "| Split | Records | Error | Unchanged | Changed/open | Closed |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for split in SPLITS:
        values = summary["splits"][split]
        split_labels = values["labels"]
        lines.append(
            f"| {split} | {values['records']:,} | "
            f"{split_labels.get('error', 0):,} | "
            f"{split_labels.get('unchanged', 0):,} | "
            f"{split_labels.get('changed_open', 0):,} | "
            f"{split_labels.get('closed', 0):,} |"
        )

    lines.extend(
        [
            "",
            "## Candidate insertion locations",
            "",
            "A ReProver completion is only a clean next-tactic example when it "
            "is inserted at a tactic boundary. Inline checkpoints are "
            "ambiguous: the proposed text can become an argument or pattern of "
            "the preceding tactic instead of a new tactic.",
            "",
            "| Location | Records | Error | Unchanged | Changed/open | Closed | Unlabeled |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for mode in ("after_by", "line_break", "inline"):
        values = summary["insertion_modes"][mode]
        mode_labels = values["labels"]
        lines.append(
            f"| `{mode}` | {values['records']:,} | "
            f"{mode_labels.get('error', 0):,} | "
            f"{mode_labels.get('unchanged', 0):,} | "
            f"{mode_labels.get('changed_open', 0):,} | "
            f"{mode_labels.get('closed', 0):,} | "
            f"{values['unlabeled']:,} |"
        )

    comparison = summary["open_state_comparison"]
    lines.extend(
        [
            "",
            "## Unchanged-state caveat",
            "",
            "The saved checkpoint and attempted state were produced by two Lean "
            "pretty-printing paths. The audit therefore compares structured "
            "goals after removing unstable metavariable numbers and whitespace, "
            "and treats Unicode `↦` and ASCII `=>` as the same lambda notation.",
            "",
            f"- Accepted open-state attempts: {comparison['accepted_open']:,}",
            f"- Equal without the printer alias: "
            f"{comparison['stable_equal']:,}",
            f"- Equal after printer normalization: "
            f"{comparison['printer_normalized_equal']:,}",
            f"- Equality requiring the printer alias: "
            f"{comparison['printer_normalization_required']:,}",
            "",
            "Before these become a final transition dataset, the unchanged "
            "examples should be rechecked through one consistent Lean path. "
            "This audit is designed to determine their scale, not to certify "
            "them as final labels.",
            "",
            "## Error subtypes",
            "",
            "| ReProver category | Count |",
            "|---|---:|",
        ]
    )
    for category, count in counts["error_subtypes"].items():
        lines.append(f"| `{category}` | {count:,} |")

    lines.extend(
        [
            "",
            "## Most common tactics among provisional unchanged examples",
            "",
            "| Tactic | Count |",
            "|---|---:|",
        ]
    )
    for item in summary["unchanged"]["top_tactics"]:
        tactic = str(item["tactic"]).replace("|", "\\|").replace("`", "\\`")
        lines.append(f"| `{tactic}` | {item['count']:,} |")

    lines.extend(
        [
            "",
            "## Integrity checks",
            "",
            f"- Results per checkpoint: "
            f"{summary['integrity']['results_per_checkpoint']}",
            f"- Unlabeled records: {counts['unlabeled']:,}",
            "- Issues: "
            f"{summary['integrity']['issues'] or {'none': 0}}",
            "",
            f"Compact audit records: `{summary['outputs']['records']}`",
            "",
            f"Readable samples: `{summary['outputs']['samples']}`",
            "",
        ]
    )
    return "\n".join(lines)


def _render_samples(
    sample_candidates: dict[str, list[dict[str, Any]]],
    *,
    sample_per_label: int,
) -> str:
    lines = [
        "# ReProver tactic-outcome audit samples",
        "",
        "Examples are selected deterministically. The `unchanged` label is "
        "provisional until a same-path Lean recheck.",
        "",
    ]
    for label in LABELS:
        lines.extend([f"## {label}", ""])
        examples = sorted(
            sample_candidates.get(label, []),
            key=lambda item: _sample_key(item["result"]["proposal_id"]),
        )[:sample_per_label]
        if not examples:
            lines.extend(["No examples.", ""])
            continue
        for number, item in enumerate(examples, start=1):
            checkpoint = item["checkpoint"]
            result = item["result"]
            comparison = item["comparison"]
            lines.extend(
                [
                    f"### {number}. `{result['proposal_id']}`",
                    "",
                    f"- Split: `{checkpoint['split']}`",
                    f"- Parent proof: `{checkpoint['parent_id']}`",
                    f"- Candidate rank: {result['rank']}",
                    f"- Insertion location: `{_insertion_mode(checkpoint)}`",
                    f"- ReProver category: "
                    f"`{result['analysis']['category']}`",
                    f"- Tactic: `{result['tactic'].replace('`', 'ˋ')}`",
                ]
            )
            if comparison is not None:
                lines.append(
                    "- Goal comparison: "
                    f"stable={comparison['stable_equal']}, "
                    "printer-normalized="
                    f"{comparison['printer_normalized_equal']}"
                )
            lines.extend(
                [
                    "",
                    "Before:",
                    "",
                    _fence(
                        _render_goals(
                            checkpoint["original_lean_output"]["goals"]
                        )
                    ),
                    "",
                    "After:",
                    "",
                    _fence(
                        _render_goals((result.get("lean_output") or {})["goals"])
                    ),
                    "",
                ]
            )
    return "\n".join(lines)


def audit_reprover_transitions(
    source_directory: Path = DEFAULT_TRANSITION_SOURCE,
    records_file: Path = DEFAULT_TRANSITION_AUDIT_RECORDS,
    summary_file: Path = DEFAULT_TRANSITION_AUDIT_SUMMARY,
    report_file: Path = DEFAULT_TRANSITION_AUDIT_REPORT,
    samples_file: Path = DEFAULT_TRANSITION_AUDIT_SAMPLES,
    *,
    sample_per_label: int = 10,
) -> dict[str, Any]:
    """Join existing ReProver records and derive preliminary four-way labels."""
    if sample_per_label <= 0:
        raise ValueError("sample_per_label must be positive")
    source_directory = source_directory.expanduser().resolve()
    checkpoints_file = source_directory / "checkpoints.jsonl"
    results_file = source_directory / "results.jsonl"
    for path in (checkpoints_file, results_file):
        if not path.is_file():
            raise ValueError(f"Missing ReProver audit input: {path}")

    checkpoints: dict[str, dict[str, Any]] = {}
    for checkpoint in _jsonl(checkpoints_file):
        checkpoint_id = checkpoint.get("checkpoint_id")
        if not isinstance(checkpoint_id, str) or not checkpoint_id:
            raise ValueError("Checkpoint is missing checkpoint_id")
        if checkpoint_id in checkpoints:
            raise ValueError(f"Duplicate checkpoint_id: {checkpoint_id}")
        split = checkpoint.get("split")
        if split not in SPLITS:
            raise ValueError(f"Invalid split for {checkpoint_id}: {split}")
        checkpoints[checkpoint_id] = checkpoint

    compact_records = []
    result_ids = set()
    results_per_checkpoint: Counter[str] = Counter()
    labels: Counter[str] = Counter()
    raw_outcomes: Counter[str] = Counter()
    error_subtypes: Counter[str] = Counter()
    issues: Counter[str] = Counter()
    split_labels: dict[str, Counter[str]] = {
        split: Counter() for split in SPLITS
    }
    split_records: Counter[str] = Counter()
    split_checkpoints: dict[str, set[str]] = {
        split: set() for split in SPLITS
    }
    split_parents: dict[str, set[str]] = {
        split: set() for split in SPLITS
    }
    insertion_mode_records: Counter[str] = Counter()
    insertion_mode_labels: dict[str, Counter[str]] = defaultdict(Counter)
    insertion_mode_unlabeled: Counter[str] = Counter()
    open_comparison: Counter[str] = Counter()
    unchanged_tactics: Counter[str] = Counter()
    unchanged_parents = set()
    unchanged_checkpoints = set()
    sample_candidates: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for result in _jsonl(results_file):
        proposal_id = result.get("proposal_id")
        if not isinstance(proposal_id, str) or not proposal_id:
            raise ValueError("Result is missing proposal_id")
        if proposal_id in result_ids:
            raise ValueError(f"Duplicate proposal_id: {proposal_id}")
        result_ids.add(proposal_id)
        checkpoint_id = result.get("checkpoint_id")
        checkpoint = checkpoints.get(checkpoint_id)
        if checkpoint is None:
            raise ValueError(
                f"Result {proposal_id} references missing checkpoint {checkpoint_id}"
            )
        results_per_checkpoint[checkpoint_id] += 1
        split = checkpoint["split"]
        split_records[split] += 1
        split_checkpoints[split].add(checkpoint_id)
        split_parents[split].add(checkpoint["parent_id"])
        insertion_mode = _insertion_mode(checkpoint)
        insertion_mode_records[insertion_mode] += 1

        if result.get("parent_id") != checkpoint.get("parent_id"):
            issues["parent_id_mismatch"] += 1
        if result.get("model_input") != checkpoint.get("model_input"):
            issues["model_input_mismatch"] += 1
        for key in ("area", "phase"):
            if result.get(key) != checkpoint.get(key):
                issues[f"{key}_mismatch"] += 1

        category = (result.get("analysis") or {}).get("category", "<missing>")
        raw_outcomes[category] += 1
        label, comparison, record_issues = _derive_label(checkpoint, result)
        for issue in record_issues:
            issues[issue] += 1
        if label is not None:
            labels[label] += 1
            split_labels[split][label] += 1
            insertion_mode_labels[insertion_mode][label] += 1
            if label == "error":
                error_subtypes[category] += 1
            if label == "unchanged":
                unchanged_tactics[result.get("tactic", "")] += 1
                unchanged_parents.add(checkpoint["parent_id"])
                unchanged_checkpoints.add(checkpoint_id)
            sample_candidates[label].append(
                {
                    "checkpoint": checkpoint,
                    "result": result,
                    "comparison": comparison,
                }
            )
        if comparison is not None:
            open_comparison["accepted_open"] += 1
            for key, value in comparison.items():
                if value:
                    open_comparison[key] += 1

        compact_records.append(
            {
                "schema_version": AUDIT_SCHEMA_VERSION,
                "proposal_id": proposal_id,
                "checkpoint_id": checkpoint_id,
                "parent_id": checkpoint["parent_id"],
                "split": split,
                "area": checkpoint["area"],
                "phase": checkpoint["phase"],
                "insertion_mode": insertion_mode,
                "rank": result.get("rank"),
                "tactic": result.get("tactic"),
                "reprover_category": category,
                "outcome_label": label,
                "before_goal_count": len(
                    checkpoint["original_lean_output"]["goals"]
                ),
                "after_goal_count": len(
                    (result.get("lean_output") or {}).get("goals", [])
                ),
                "goal_comparison": comparison,
                "issues": record_issues,
            }
        )
        if label is None:
            insertion_mode_unlabeled[insertion_mode] += 1

    missing_result_checkpoints = set(checkpoints) - set(results_per_checkpoint)
    if missing_result_checkpoints:
        issues["checkpoints_without_results"] = len(missing_result_checkpoints)
    result_count_distribution = Counter(results_per_checkpoint.values())
    parents = {checkpoint["parent_id"] for checkpoint in checkpoints.values()}
    labeled = sum(labels.values())
    unlabeled = len(compact_records) - labeled
    split_summary = {}
    for split in SPLITS:
        split_summary[split] = {
            "records": split_records[split],
            "checkpoints": len(split_checkpoints[split]),
            "parents": len(split_parents[split]),
            "labels": _counter_dict(split_labels[split]),
        }

    summary = {
        "schema_version": AUDIT_SCHEMA_VERSION,
        "purpose": "preliminary_reprover_tactic_outcome_audit",
        "label_definition": {
            "error": sorted(ERROR_CATEGORIES),
            "unchanged": (
                "accepted with open goals; normalized structured goal state equal"
            ),
            "changed_open": (
                "accepted with open goals; normalized structured goal state differs"
            ),
            "closed": "accepted with no goals",
        },
        "label_status": "preliminary_analysis_only",
        "source": {
            "directory": str(source_directory),
            "checkpoints": str(checkpoints_file),
            "results": str(results_file),
            "checkpoints_sha256": _sha256_file(checkpoints_file),
            "results_sha256": _sha256_file(results_file),
        },
        "counts": {
            "checkpoints": len(checkpoints),
            "results": len(compact_records),
            "parents": len(parents),
            "labeled": labeled,
            "unlabeled": unlabeled,
            "labels": _counter_dict(labels),
            "raw_outcomes": _counter_dict(raw_outcomes),
            "error_subtypes": _counter_dict(error_subtypes),
        },
        "splits": split_summary,
        "insertion_modes": {
            mode: {
                "records": insertion_mode_records[mode],
                "labels": _counter_dict(insertion_mode_labels[mode]),
                "unlabeled": insertion_mode_unlabeled[mode],
            }
            for mode in ("after_by", "line_break", "inline")
        },
        "open_state_comparison": {
            key: open_comparison[key]
            for key in (
                "accepted_open",
                "stable_equal",
                "printer_normalized_equal",
                "printer_normalization_required",
            )
        },
        "unchanged": {
            "records": labels["unchanged"],
            "checkpoints": len(unchanged_checkpoints),
            "parents": len(unchanged_parents),
            "unique_tactics": len(unchanged_tactics),
            "top_tactics": _top_tactics(unchanged_tactics),
        },
        "integrity": {
            "issues": _counter_dict(issues),
            "results_per_checkpoint": _counter_dict(result_count_distribution),
        },
        "quality_gate": {
            "state": "passed" if not issues and unlabeled == 0 else "needs_review",
            "labels_are_final": False,
            "reason": (
                "Audit integrity passed; unchanged labels still require a "
                "same-path Lean recheck before final dataset construction."
                if not issues and unlabeled == 0
                else "Structural or labeling issues require review."
            ),
        },
        "outputs": {
            "records": str(records_file.expanduser().resolve()),
            "summary": str(summary_file.expanduser().resolve()),
            "report": str(report_file.expanduser().resolve()),
            "samples": str(samples_file.expanduser().resolve()),
        },
    }

    _write_jsonl(records_file, compact_records)
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(
        report_file.expanduser().resolve(), _render_report(summary)
    )
    _atomic_write_text(
        samples_file.expanduser().resolve(),
        _render_samples(sample_candidates, sample_per_label=sample_per_label),
    )
    return summary

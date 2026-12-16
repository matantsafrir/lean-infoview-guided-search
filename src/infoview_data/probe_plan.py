"""Freeze reproducible development, control, and pilot sets for probing."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.goal_length_audit import DEFAULT_GOAL_LENGTH_RECORDS
from infoview_data.probe_labels import DEFAULT_PROBE_LABEL_DIRECTORY
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file


PROBE_PLAN_SCHEMA_VERSION = "1.0.0"
DEFAULT_PROBE_PLAN_SEED = "active-goal-probe-plan-v1"
DEFAULT_PROBE_FOLDS = 5
DEFAULT_PROBE_PILOT_PER_SPLIT = 2_000
DEFAULT_PROBE_PLAN_DIRECTORY = DEFAULT_PROBE_LABEL_DIRECTORY
DEFAULT_PROBE_PLAN_SUMMARY = DEFAULT_PROBE_PLAN_DIRECTORY / "plan_summary.json"
DEFAULT_PROBE_PLAN_REPORT = PROJECT_ROOT / "reports" / "active_goal_probe_plan.md"
PLAN_FILES = {
    "validation": "validation_manifest.jsonl",
    "test": "test_manifest.jsonl",
    "matched_test": "test_length_source_matched.jsonl",
    "pilot_validation": "pilot_validation_manifest.jsonl",
    "pilot_test": "pilot_test_manifest.jsonl",
}


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _stable_hash(seed: str, *values: object) -> str:
    joined = "\0".join((seed, *(str(value) for value in values)))
    return hashlib.sha256(joined.encode()).hexdigest()


def _load_unique(path: Path, *, name: str) -> dict[str, dict[str, Any]]:
    records = {}
    for record in _jsonl(path):
        example_id = record.get("example_id")
        if not isinstance(example_id, str):
            raise ValueError(f"{name} record lacks a string example_id")
        if example_id in records:
            raise ValueError(f"Duplicate example ID in {name}: {example_id}")
        records[example_id] = record
    return records


def _join_labels_and_lengths(
    labels: dict[str, dict[str, Any]],
    lengths: dict[str, dict[str, Any]],
    *,
    split: str,
) -> list[dict[str, Any]]:
    label_ids = set(labels)
    length_ids = {
        example_id
        for example_id, record in lengths.items()
        if record.get("split") == split
    }
    if label_ids != length_ids:
        raise ValueError(
            f"Label/length coverage mismatch for {split}: "
            f"{len(label_ids - length_ids)} labels lack lengths and "
            f"{len(length_ids - label_ids)} lengths lack labels"
        )
    joined = []
    for example_id, label in labels.items():
        length = lengths[example_id]
        if label["split"] != split or length["split"] != split:
            raise ValueError(f"Split mismatch for {example_id}")
        if label["parent_id"] != length["parent_id"]:
            raise ValueError(f"Parent mismatch for {example_id}")
        if label["source_kind"] != length["source_kind"]:
            raise ValueError(f"Source mismatch for {example_id}")
        if bool(label["label"]) != bool(length["active_goals"]):
            raise ValueError(f"Goal-status mismatch for {example_id}")
        joined.append(
            {
                "schema_version": PROBE_PLAN_SCHEMA_VERSION,
                "example_id": example_id,
                "parent_id": label["parent_id"],
                "split": split,
                "source_kind": label["source_kind"],
                "row_index": label["row_index"],
                "input_sha256": label["input_sha256"],
                "prompt_tokens": length["prompt_tokens"],
                "label": label["label"],
                "label_name": label["label_name"],
            }
        )
    return sorted(joined, key=lambda record: record["row_index"])


def _parent_counts(rows: list[dict[str, Any]]) -> dict[str, Counter]:
    groups: dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        values = groups[row["parent_id"]]
        values["records"] += 1
        values["active" if row["label"] else "no_goals"] += 1
        values[row["source_kind"]] += 1
    return groups


def _assign_parent_folds(
    rows: list[dict[str, Any]],
    *,
    fold_count: int,
    seed: str,
) -> dict[str, int]:
    if fold_count < 2:
        raise ValueError("At least two validation folds are required")
    parents = _parent_counts(rows)
    if fold_count > len(parents):
        raise ValueError("Cannot create more folds than validation proof parents")
    dimensions = ("records", "active", "no_goals", "positive", "reprover")
    totals = Counter()
    for values in parents.values():
        totals.update(values)
    targets = {
        dimension: max(totals[dimension] / fold_count, 1.0)
        for dimension in dimensions
    }
    ordered_parents = sorted(
        parents,
        key=lambda parent_id: (
            -parents[parent_id]["records"],
            _stable_hash(seed, "parent-order", parent_id),
        ),
    )
    fold_counts = [Counter() for _ in range(fold_count)]
    assignments = {}
    for parent_id in ordered_parents:
        parent = parents[parent_id]

        def cost(fold: int) -> tuple[float, str]:
            before = fold_counts[fold]
            increase = sum(
                (
                    ((before[dimension] + parent[dimension]) / targets[dimension])
                    ** 2
                    - (before[dimension] / targets[dimension]) ** 2
                )
                for dimension in dimensions
            )
            return increase, _stable_hash(seed, "fold-tie", parent_id, fold)

        selected = min(range(fold_count), key=cost)
        assignments[parent_id] = selected
        fold_counts[selected].update(parent)
    return assignments


def _exact_match_pairs(
    rows: list[dict[str, Any]],
    *,
    seed: str,
    purpose: str,
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    cells: dict[tuple[str, int], dict[int, list[dict[str, Any]]]] = defaultdict(
        lambda: {0: [], 1: []}
    )
    for row in rows:
        cells[(row["source_kind"], row["prompt_tokens"])][row["label"]].append(row)
    pairs = []
    for cell, labels in sorted(cells.items()):
        inactive = sorted(
            labels[0],
            key=lambda row: _stable_hash(
                seed, purpose, "no-goals", row["example_id"]
            ),
        )
        active = sorted(
            labels[1],
            key=lambda row: _stable_hash(
                seed, purpose, "active", row["example_id"]
            ),
        )
        for index in range(min(len(inactive), len(active))):
            pair = (inactive[index], active[index])
            pairs.append(pair)
    return sorted(
        pairs,
        key=lambda pair: _stable_hash(
            seed, purpose, "pair", pair[0]["example_id"], pair[1]["example_id"]
        ),
    )


def _flatten_pairs(
    pairs: list[tuple[dict[str, Any], dict[str, Any]]],
) -> list[dict[str, Any]]:
    return sorted(
        [row for pair in pairs for row in pair],
        key=lambda row: row["row_index"],
    )


def _pilot_from_pairs(
    pairs: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    count: int,
) -> list[dict[str, Any]]:
    if count <= 0 or count % 2:
        raise ValueError("Pilot count per split must be a positive even number")
    if count > 2 * len(pairs):
        raise ValueError(
            f"Requested {count} pilot examples but only {2 * len(pairs)} "
            "exactly matched examples are available"
        )
    return _flatten_pairs(pairs[: count // 2])


def _write_manifest(path: Path, rows: list[dict[str, Any]]) -> None:
    _atomic_write_text(
        path,
        "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
            for row in rows
        ),
    )


def _counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    labels = Counter(row["label_name"] for row in rows)
    sources = Counter(row["source_kind"] for row in rows)
    return {
        "records": len(rows),
        "parents": len({row["parent_id"] for row in rows}),
        "labels": dict(labels),
        "sources": dict(sources),
    }


def _fold_counts(
    rows: list[dict[str, Any]], fold_count: int
) -> list[dict[str, Any]]:
    return [
        {"fold": fold, **_counts([row for row in rows if row["fold"] == fold])}
        for fold in range(fold_count)
    ]


def _matched_exactly(rows: list[dict[str, Any]]) -> bool:
    active = Counter(
        (row["source_kind"], row["prompt_tokens"])
        for row in rows
        if row["label"] == 1
    )
    inactive = Counter(
        (row["source_kind"], row["prompt_tokens"])
        for row in rows
        if row["label"] == 0
    )
    return active == inactive


def _render_report(summary: dict[str, Any]) -> str:
    question = summary["research_question"]
    lines = [
        "# Active-goal probe experiment plan",
        "",
        f"> {question}",
        "",
        "This plan was frozen before extracting model representations or "
        "training any probe.",
        "",
        "## Main datasets",
        "",
        "| Dataset | Examples | Proof parents | Active | No active goals |",
        "|---|---:|---:|---:|---:|",
    ]
    for key, label in (
        ("validation", "Validation development set"),
        ("test", "Natural test set"),
        ("matched_test", "Exact-length-and-source-matched test"),
        ("pilot_validation", "Pilot validation"),
        ("pilot_test", "Pilot test"),
    ):
        values = summary["datasets"][key]
        lines.append(
            f"| {label} | {values['records']:,} | {values['parents']:,} | "
            f"{values['labels'].get('active_goals', 0):,} | "
            f"{values['labels'].get('no_active_goals', 0):,} |"
        )
    lines.extend(
        [
            "",
            "## Temporary validation folds",
            "",
            "The folds are used only to select the linear classifier's "
            "regularization strength. After that choice, the final probe is "
            "trained on every validation example.",
            "",
            "| Fold | Examples | Proof parents | Active | No active goals |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for values in summary["validation_folds"]:
        lines.append(
            f"| {values['fold']} | {values['records']:,} | "
            f"{values['parents']:,} | "
            f"{values['labels'].get('active_goals', 0):,} | "
            f"{values['labels'].get('no_active_goals', 0):,} |"
        )
    lines.extend(
        [
            "",
            "All snapshots from one original proof receive the same fold.",
            "",
            "## Matched control",
            "",
            "The matched test set contains an equal active/no-goal example at "
            "every retained combination of exact prompt-token length and source "
            "type. It is used only as a control; the natural test remains the "
            "primary real-distribution evaluation.",
            "",
            f"- Exact length/source balance verified: "
            f"**{summary['quality_gate']['matched_test_exact']}**",
            f"- Matched-test retention: "
            f"**{summary['matched_test_retention']:.1%}**",
            "",
            "## Pilot",
            "",
            "The pilot uses exactly length-and-source-matched examples from both "
            "validation and test. It checks the extraction and probing pipeline "
            "before the full GPU run.",
            "",
            "## Integrity checks",
            "",
            f"- Label/length joins: **{summary['quality_gate']['join']}**",
            f"- Validation/test parent overlap: "
            f"**{summary['quality_gate']['cross_split_parent_overlap']}**",
            f"- Parent assigned to multiple folds: "
            f"**{summary['quality_gate']['parents_in_multiple_folds']}**",
            f"- Test labels used while creating folds: "
            f"**{summary['quality_gate']['test_labels_used_for_folds']}**",
        ]
    )
    return "\n".join(lines) + "\n"


def prepare_active_goal_probe_plan(
    labels_directory: Path = DEFAULT_PROBE_LABEL_DIRECTORY,
    length_records_file: Path = DEFAULT_GOAL_LENGTH_RECORDS,
    output_directory: Path = DEFAULT_PROBE_PLAN_DIRECTORY,
    summary_file: Path = DEFAULT_PROBE_PLAN_SUMMARY,
    report_file: Path = DEFAULT_PROBE_PLAN_REPORT,
    *,
    fold_count: int = DEFAULT_PROBE_FOLDS,
    pilot_per_split: int = DEFAULT_PROBE_PILOT_PER_SPLIT,
    seed: str = DEFAULT_PROBE_PLAN_SEED,
) -> dict[str, Any]:
    """Freeze proof-level folds, natural tests, matched controls, and pilots."""
    validation_labels_file = labels_directory / "validation_labels.jsonl"
    test_labels_file = labels_directory / "test_labels.jsonl"
    for path in (validation_labels_file, test_labels_file, length_records_file):
        if not path.is_file():
            raise ValueError(f"Missing probe-planning input: {path}")

    validation_labels = _load_unique(validation_labels_file, name="validation labels")
    test_labels = _load_unique(test_labels_file, name="test labels")
    lengths = _load_unique(length_records_file, name="length audit")
    validation = _join_labels_and_lengths(
        validation_labels, lengths, split="validation"
    )
    test = _join_labels_and_lengths(test_labels, lengths, split="test")
    validation_parents = {row["parent_id"] for row in validation}
    test_parents = {row["parent_id"] for row in test}
    cross_split_parents = validation_parents & test_parents
    if cross_split_parents:
        raise ValueError(
            f"Found {len(cross_split_parents)} parents in validation and test"
        )

    fold_assignments = _assign_parent_folds(
        validation, fold_count=fold_count, seed=seed
    )
    validation_with_folds = [
        {**row, "fold": fold_assignments[row["parent_id"]]} for row in validation
    ]
    parent_fold_sets: dict[str, set[int]] = defaultdict(set)
    for row in validation_with_folds:
        parent_fold_sets[row["parent_id"]].add(row["fold"])
    parents_in_multiple_folds = sum(
        len(folds) != 1 for folds in parent_fold_sets.values()
    )
    if parents_in_multiple_folds:
        raise AssertionError("A validation parent was assigned to multiple folds")

    validation_pairs = _exact_match_pairs(
        validation_with_folds, seed=seed, purpose="pilot-validation"
    )
    test_pairs = _exact_match_pairs(test, seed=seed, purpose="matched-test")
    matched_test = _flatten_pairs(test_pairs)
    pilot_validation = _pilot_from_pairs(
        validation_pairs, count=pilot_per_split
    )
    pilot_test = _pilot_from_pairs(test_pairs, count=pilot_per_split)
    if not all(
        _matched_exactly(rows)
        for rows in (matched_test, pilot_validation, pilot_test)
    ):
        raise AssertionError("A matched probe dataset is not exactly matched")

    datasets = {
        "validation": validation_with_folds,
        "test": test,
        "matched_test": matched_test,
        "pilot_validation": pilot_validation,
        "pilot_test": pilot_test,
    }
    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    artifacts = {}
    for name, rows in datasets.items():
        output_file = output_directory / PLAN_FILES[name]
        _write_manifest(output_file, rows)
        artifacts[name] = {
            "path": str(output_file),
            "sha256": _sha256_file(output_file),
        }

    summary = {
        "schema_version": PROBE_PLAN_SCHEMA_VERSION,
        "state": "complete",
        "research_question": (
            "At which layers can a linear classifier predict whether active Lean "
            "goals remain, and how does this differ between the base and SFT models?"
        ),
        "selection": {
            "seed": seed,
            "validation_folds": fold_count,
            "pilot_examples_per_split": pilot_per_split,
            "matched_control": "exact prompt tokens and source kind",
            "test_used_for_fold_selection": False,
        },
        "datasets": {name: _counts(rows) for name, rows in datasets.items()},
        "validation_folds": _fold_counts(validation_with_folds, fold_count),
        "matched_test_retention": round(len(matched_test) / len(test), 6),
        "quality_gate": {
            "join": "passed",
            "cross_split_parent_overlap": len(cross_split_parents),
            "parents_in_multiple_folds": parents_in_multiple_folds,
            "matched_test_exact": _matched_exactly(matched_test),
            "pilot_validation_exact": _matched_exactly(pilot_validation),
            "pilot_test_exact": _matched_exactly(pilot_test),
            "test_labels_used_for_folds": False,
        },
        "artifacts": {
            "inputs": {
                "validation_labels_sha256": _sha256_file(validation_labels_file),
                "test_labels_sha256": _sha256_file(test_labels_file),
                "length_records_sha256": _sha256_file(length_records_file),
            },
            "outputs": artifacts,
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(summary))
    return summary

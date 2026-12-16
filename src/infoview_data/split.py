"""Deterministic theorem-level splits for positive and future derived records."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from infoview_data.annotations import derive_annotations
from infoview_data.shards import (
    DEFAULT_SHARD_OUTPUT,
    _atomic_write_json,
    _atomic_write_text,
    _module_parts,
    _sha256_file,
    load_corpus_manifest,
)
from infoview_data.validation import validate_canonical_records


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SPLIT_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "positive_dataset_split"
)
DEFAULT_SPLIT_ASSIGNMENTS = DEFAULT_SPLIT_DIRECTORY / "assignments.jsonl"
DEFAULT_SPLIT_SUMMARY = DEFAULT_SPLIT_DIRECTORY / "summary.json"
DEFAULT_SPLIT_REPORT = PROJECT_ROOT / "reports" / "positive_dataset_split.md"
DEFAULT_SPLIT_SEED = "lean-infoview-mathlib-positive-v1"
DEFAULT_SPLIT_RATIOS = {"train": 0.8, "validation": 0.1, "test": 0.1}
SPLIT_SCHEMA_VERSION = "1.0.0"


@dataclass
class _Parent:
    parent_id: str
    declaration: str
    module: str
    area: str
    declaration_kind: str
    proof_kind: str
    records: int = 0
    token_prefix_records: int = 0
    completion_records: int = 0
    statuses: Counter[str] = field(default_factory=Counter)


def _allocate_counts(total: int, ratios: dict[str, float]) -> dict[str, int]:
    """Allocate exact integer counts with the largest-remainder method."""
    if total < 0:
        raise ValueError("Split total cannot be negative")
    if not ratios or any(value < 0 for value in ratios.values()):
        raise ValueError("Split ratios must be nonnegative")
    if not math.isclose(sum(ratios.values()), 1.0, abs_tol=1e-12):
        raise ValueError("Split ratios must sum to one")
    raw = {name: total * ratio for name, ratio in ratios.items()}
    counts = {name: math.floor(value) for name, value in raw.items()}
    remaining = total - sum(counts.values())
    priority = sorted(
        ratios,
        key=lambda name: (-(raw[name] - counts[name]), list(ratios).index(name)),
    )
    for name in priority[:remaining]:
        counts[name] += 1
    return counts


def _split_rank(parent_id: str, seed: str) -> str:
    return hashlib.sha256(f"{seed}\0{parent_id}".encode()).hexdigest()


def _assign_parent_ids(
    parent_ids: list[str],
    seed: str,
    ratios: dict[str, float] | None = None,
) -> dict[str, str]:
    """Hash-shuffle parent IDs and assign exact split sizes."""
    selected_ratios = dict(ratios or DEFAULT_SPLIT_RATIOS)
    if len(set(parent_ids)) != len(parent_ids):
        raise ValueError("Cannot split duplicate parent IDs")
    counts = _allocate_counts(len(parent_ids), selected_ratios)
    ordered = sorted(parent_ids, key=lambda value: (_split_rank(value, seed), value))
    assignments = {}
    offset = 0
    for split, count in counts.items():
        for parent_id in ordered[offset : offset + count]:
            assignments[parent_id] = split
        offset += count
    if offset != len(ordered) or len(assignments) != len(ordered):
        raise AssertionError("Split assignment did not cover every parent")
    return assignments


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error
    return records


def _collect_parents(manifest_file: Path, shard_root: Path) -> tuple[Any, dict[str, _Parent]]:
    manifest = load_corpus_manifest(manifest_file)
    parents: dict[str, _Parent] = {}
    root = shard_root.expanduser().resolve()
    for entry in manifest.entries:
        canonical_file = root.joinpath(*_module_parts(entry.module), "canonical.jsonl")
        if not canonical_file.is_file():
            raise ValueError(f"Missing canonical data for {entry.module}")
        records = _read_jsonl(canonical_file)
        validate_canonical_records(records)
        for record in records:
            declaration = record["declaration"]
            parent_id = declaration["id"]
            if record["variant"]["parent_id"] != parent_id:
                raise ValueError(f"Variant parent mismatch in record {record['id']}")
            identity = (
                declaration["name"],
                declaration["module"],
                entry.area,
                declaration["kind"],
                declaration["proof_kind"],
            )
            parent = parents.get(parent_id)
            if parent is None:
                parent = _Parent(parent_id, *identity)
                parents[parent_id] = parent
            elif (
                parent.declaration,
                parent.module,
                parent.area,
                parent.declaration_kind,
                parent.proof_kind,
            ) != identity:
                raise ValueError(f"Conflicting metadata for parent {parent_id}")
            parent.records += 1
            if record["cursor"]["kind"] == "completion":
                parent.completion_records += 1
            else:
                parent.token_prefix_records += 1
            parent.statuses[derive_annotations(record["lean_output"])["status"]] += 1
    invalid = [parent.parent_id for parent in parents.values() if parent.completion_records != 1]
    if invalid:
        raise ValueError(
            f"{len(invalid)} parents do not have exactly one completion record"
        )
    return manifest, parents


def _assignment_payload(parent: _Parent, split: str) -> dict[str, Any]:
    return {
        "schema_version": SPLIT_SCHEMA_VERSION,
        "parent_id": parent.parent_id,
        "split": split,
        "declaration": parent.declaration,
        "module": parent.module,
        "area": parent.area,
        "declaration_kind": parent.declaration_kind,
        "proof_kind": parent.proof_kind,
        "records": parent.records,
        "token_prefix_records": parent.token_prefix_records,
        "completion_records": parent.completion_records,
    }


def _build_summary(
    manifest: Any,
    parents: dict[str, _Parent],
    assignments: dict[str, str],
    ratios: dict[str, float],
    seed: str,
    assignments_file: Path,
) -> dict[str, Any]:
    split_stats: dict[str, dict[str, Any]] = {}
    for split in ratios:
        selected = [
            parent for parent_id, parent in parents.items() if assignments[parent_id] == split
        ]
        area_proofs = Counter(parent.area for parent in selected)
        area_records = Counter()
        statuses = Counter()
        for parent in selected:
            area_records[parent.area] += parent.records
            statuses.update(parent.statuses)
        split_stats[split] = {
            "proofs": len(selected),
            "records": sum(parent.records for parent in selected),
            "token_prefix_records": sum(
                parent.token_prefix_records for parent in selected
            ),
            "completion_records": sum(parent.completion_records for parent in selected),
            "derived_statuses": dict(sorted(statuses.items())),
            "areas": {
                area: {
                    "proofs": area_proofs[area],
                    "records": area_records[area],
                }
                for area in sorted({parent.area for parent in parents.values()})
            },
        }

    total_records = sum(parent.records for parent in parents.values())
    try:
        portable_assignment_path = assignments_file.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        portable_assignment_path = assignments_file.as_posix()
    return {
        "schema_version": SPLIT_SCHEMA_VERSION,
        "dataset": "mathlib_positive",
        "state": "complete",
        "manifest": {
            "name": manifest.name,
            "fingerprint": manifest.fingerprint,
            "files": len(manifest.entries),
        },
        "algorithm": {
            "name": "sha256_rank_exact_counts",
            "unit": "parent theorem or lemma",
            "seed": seed,
            "ratios": ratios,
        },
        "assignments": {
            "file": portable_assignment_path,
            "sha256": _sha256_file(assignments_file),
            "parents": len(parents),
        },
        "coverage": {
            "proofs": len(parents),
            "records": total_records,
            "assigned_proofs": sum(values["proofs"] for values in split_stats.values()),
            "assigned_records": sum(
                values["records"] for values in split_stats.values()
            ),
            "cross_split_parent_overlap": 0,
        },
        "splits": split_stats,
    }


def _render_report(summary: dict[str, Any]) -> str:
    coverage = summary["coverage"]
    splits = summary["splits"]
    lines = [
        "# Positive dataset theorem-level split",
        "",
        "Every original theorem or lemma is assigned to exactly one split. All of its "
        "current prefixes, its completion record, and any future generated variants must "
        "inherit this assignment.",
        "",
        "## Method",
        "",
        f"- Unit: **{summary['algorithm']['unit']}**.",
        f"- Seed: `{summary['algorithm']['seed']}`.",
        "- Assignment: order parent IDs by a seeded SHA-256 rank, then allocate exact "
        "80%/10%/10% proof counts.",
        "- No mathematical families or theorem names were manually assigned.",
        "",
        "## Coverage",
        "",
        f"- {coverage['proofs']:,} proofs and {coverage['records']:,} records assigned.",
        f"- Cross-split parent overlap: {coverage['cross_split_parent_overlap']}.",
        "",
        "| Split | Proofs | Proof share | Records | Record share | Prefixes | Completions |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for split, values in splits.items():
        lines.append(
            f"| {split} | {values['proofs']:,} | "
            f"{values['proofs'] / coverage['proofs']:.1%} | "
            f"{values['records']:,} | {values['records'] / coverage['records']:.1%} | "
            f"{values['token_prefix_records']:,} | "
            f"{values['completion_records']:,} |"
        )

    areas = next(iter(splits.values()))["areas"]
    lines.extend(
        [
            "",
            "## Proof counts by mathematical area",
            "",
            "| Area | Train | Validation | Test | Total |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for area in areas:
        values = {split: stats["areas"][area]["proofs"] for split, stats in splits.items()}
        lines.append(
            f"| {area} | {values['train']:,} | {values['validation']:,} | "
            f"{values['test']:,} | {sum(values.values()):,} |"
        )
    lines.extend(
        [
            "",
            "Record shares need not be exactly 80/10/10 because proofs have different "
            "numbers of prefixes. The split is intentionally performed at the proof level, "
            "which is the unit required to prevent leakage.",
            "",
        ]
    )
    return "\n".join(lines)


def split_positive_dataset(
    manifest_file: Path,
    shard_root: Path = DEFAULT_SHARD_OUTPUT,
    assignments_output: Path = DEFAULT_SPLIT_ASSIGNMENTS,
    summary_output: Path = DEFAULT_SPLIT_SUMMARY,
    report_output: Path = DEFAULT_SPLIT_REPORT,
    seed: str = DEFAULT_SPLIT_SEED,
    ratios: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Create a complete, deterministic parent-proof assignment manifest."""
    selected_ratios = dict(ratios or DEFAULT_SPLIT_RATIOS)
    manifest, parents = _collect_parents(manifest_file, shard_root)
    assignments = _assign_parent_ids(list(parents), seed, selected_ratios)

    assignment_path = assignments_output.expanduser().resolve()
    assignment_lines = []
    for parent_id in sorted(parents):
        payload = _assignment_payload(parents[parent_id], assignments[parent_id])
        assignment_lines.append(
            json.dumps(payload, ensure_ascii=False, sort_keys=True)
        )
    _atomic_write_text(assignment_path, "\n".join(assignment_lines) + "\n")

    summary = _build_summary(
        manifest,
        parents,
        assignments,
        selected_ratios,
        seed,
        assignment_path,
    )
    _atomic_write_json(summary_output.expanduser().resolve(), summary)
    _atomic_write_text(report_output.expanduser().resolve(), _render_report(summary))
    return summary

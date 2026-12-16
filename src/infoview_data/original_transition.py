"""Sample original Mathlib proof locations for ReProver transition data.

This differs deliberately from a ReProver-guided proof search.  The location is
chosen from the original, completed Mathlib proof before ReProver is run.  One
location is retained per proof, and the existing proof-level data split is
preserved.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from infoview_data.extract import PROJECT_ROOT
from infoview_data.reprover_pilot import (
    _candidate_from_record,
    _load_assignments,
    _read_jsonl,
    _stable_hash,
    _write_jsonl,
)
from infoview_data.shards import (
    DEFAULT_SHARD_OUTPUT,
    _atomic_write_json,
    _atomic_write_text,
    _module_parts,
    _sha256_file,
    load_corpus_manifest,
)
from infoview_data.split import DEFAULT_SPLIT_ASSIGNMENTS
from infoview_data.training import to_training_record


ORIGINAL_TRANSITION_SCHEMA_VERSION = "1.0.0"
DEFAULT_ORIGINAL_TRANSITION_SEED = "original-mathlib-transition-v1"
DEFAULT_ORIGINAL_TRANSITION_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "reprover_original_transition_smoke"
)
DEFAULT_ORIGINAL_TRANSITION_CHECKPOINTS = (
    DEFAULT_ORIGINAL_TRANSITION_DIRECTORY / "checkpoints.jsonl"
)
DEFAULT_ORIGINAL_TRANSITION_PREPARATION = (
    DEFAULT_ORIGINAL_TRANSITION_DIRECTORY / "preparation.json"
)
DEFAULT_ORIGINAL_TRANSITION_REPORT = (
    PROJECT_ROOT / "reports" / "reprover_original_transition_smoke.md"
)
SPLITS = ("train", "validation", "test")


def _split_targets(count: int) -> dict[str, int]:
    """Use the project's 80/10/10 proof split for a finite smoke sample."""
    if count <= 0:
        raise ValueError("The location count must be positive")
    validation = count // 10
    test = count // 10
    return {
        "train": count - validation - test,
        "validation": validation,
        "test": test,
    }


def _actual_by_proof(records: list[dict[str, Any]]) -> bool:
    token_records = [
        record
        for record in records
        if record.get("cursor", {}).get("kind") == "token"
        and record.get("variant", {}).get("kind") == "base_prefix"
    ]
    if not token_records:
        return False
    first = min(token_records, key=lambda record: record["cursor"]["index"])
    return first["cursor"]["token_text"] == "by"


def _parent_candidates(
    records: list[dict[str, Any]],
    assignment: dict[str, Any],
    source_file: Path,
    project_file: str,
    source_bytes: bytes,
    source_sha256: str,
    *,
    max_state_characters: int,
    max_state_utf8_bytes: int,
) -> list[dict[str, Any]]:
    """Return conservative complete-tactic boundaries in one actual `by` proof."""
    if not _actual_by_proof(records):
        return []
    token_records = [
        record for record in records if record.get("cursor", {}).get("kind") == "token"
    ]
    last_token_index = max(record["cursor"]["index"] for record in token_records)
    candidates = []
    for record in token_records:
        candidate = _candidate_from_record(
            record,
            assignment,
            source_file,
            project_file,
            source_bytes,
            source_sha256,
            last_token_index,
            max_state_characters,
            max_state_utf8_bytes,
            True,
        )
        if candidate is None:
            continue
        training = to_training_record(record)
        candidate.update(
            {
                "schema_version": ORIGINAL_TRANSITION_SCHEMA_VERSION,
                "initial_code": training["input"],
                "initial_state": training["target"],
                "transition_boundary": {
                    "validated": True,
                    "method": "original_mathlib_complete_tactic_boundary_v1",
                    "after_by": record["cursor"]["token_text"] == "by",
                    "requires_open_goals": True,
                    "requires_no_substantive_error_beyond_unsolved_goals": True,
                    "requires_following_original_line_break_unless_after_by": True,
                },
            }
        )
        candidates.append(candidate)
    return candidates


def _choose_one_location_per_proof(
    candidates: list[dict[str, Any]], seed: str
) -> list[dict[str, Any]]:
    by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for candidate in candidates:
        by_parent[candidate["parent_id"]].append(candidate)
    selected = []
    for parent_id, values in sorted(by_parent.items()):
        choice = min(
            values,
            key=lambda value: (
                _stable_hash(seed, "location", parent_id, value["checkpoint_id"]),
                value["checkpoint_id"],
            ),
        )
        selected.append(choice)
    return selected


def _select_proofs(
    locations: list[dict[str, Any]], count: int | None, seed: str
) -> list[dict[str, Any]]:
    by_split = {
        split: sorted(
            (location for location in locations if location["split"] == split),
            key=lambda location: (
                _stable_hash(seed, "proof", split, location["parent_id"]),
                location["parent_id"],
            ),
        )
        for split in SPLITS
    }
    if count is None:
        selected = [location for split in SPLITS for location in by_split[split]]
    else:
        targets = _split_targets(count)
        shortages = {
            split: (targets[split], len(by_split[split]))
            for split in SPLITS
            if len(by_split[split]) < targets[split]
        }
        if shortages:
            detail = ", ".join(
                f"{split}: requested {wanted}, found {found}"
                for split, (wanted, found) in shortages.items()
            )
            raise ValueError(f"Not enough eligible proofs for the requested sample ({detail})")
        selected = [
            location
            for split in SPLITS
            for location in by_split[split][: targets[split]]
        ]
    for location in selected:
        location["selection"] = {
            "method": "fixed_seed_one_original_location_per_proof",
            "seed": seed,
            "selected_before_reprover_generation": True,
            "requested_total": count,
        }
    return selected


def _render_report(summary: dict[str, Any]) -> str:
    counts = summary["counts"]
    lines = [
        "# Original-proof ReProver transition smoke test",
        "",
        "The locations come from completed Mathlib proofs, not from a ReProver "
        "search trajectory. One location was chosen per proof before ReProver "
        "generated any candidate tactic.",
        "",
        f"- Selected original proof locations: {counts['selected_locations']:,}",
        f"- Eligible `by` proofs: {counts['eligible_proofs']:,}",
        f"- Eligible complete-tactic boundaries: {counts['eligible_boundaries']:,}",
        f"- Selected immediately after `by`: {counts['selected_after_by']:,}",
        f"- Selected later in the original proof: {counts['selected_later']:,}",
        "",
        "| Split | Selected proofs |",
        "|---|---:|",
    ]
    for split in SPLITS:
        lines.append(f"| {split} | {counts['splits'].get(split, 0):,} |")
    lines.extend(
        [
            "",
            "Every selected state has active goals and was accepted by Lean as a "
            "complete prefix. Non-initial locations must also end before the next "
            "original proof line, which conservatively avoids stopping inside a "
            "multi-token tactic.",
            "",
            "The next stage asks ReProver for five tactics per location, removes "
            "exact duplicates, and has Lean evaluate every retained transition.",
            "",
        ]
    )
    return "\n".join(lines)


def prepare_original_transition_locations(
    manifest_file: Path,
    shard_root: Path = DEFAULT_SHARD_OUTPUT,
    assignments_file: Path = DEFAULT_SPLIT_ASSIGNMENTS,
    output_file: Path = DEFAULT_ORIGINAL_TRANSITION_CHECKPOINTS,
    summary_file: Path = DEFAULT_ORIGINAL_TRANSITION_PREPARATION,
    report_file: Path = DEFAULT_ORIGINAL_TRANSITION_REPORT,
    *,
    count: int | None = 200,
    seed: str = DEFAULT_ORIGINAL_TRANSITION_SEED,
    max_state_characters: int = 4000,
    max_state_utf8_bytes: int = 2299,
) -> dict[str, Any]:
    """Freeze original proof locations without observing ReProver outcomes."""
    manifest = load_corpus_manifest(manifest_file)
    assignments = _load_assignments(assignments_file, SPLITS)
    root = shard_root.expanduser().resolve()
    candidates: list[dict[str, Any]] = []
    actual_by_parents = set()

    for entry in manifest.entries:
        module_assignments = {
            parent_id: assignment
            for parent_id, assignment in assignments.items()
            if assignment["module"] == entry.module
        }
        if not module_assignments:
            continue
        canonical_file = root.joinpath(*_module_parts(entry.module), "canonical.jsonl")
        if not canonical_file.is_file():
            raise ValueError(f"Missing canonical shard for {entry.module}")
        by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for record in _read_jsonl(canonical_file):
            parent_id = record["variant"]["parent_id"]
            if parent_id in module_assignments:
                by_parent[parent_id].append(record)

        source_bytes = entry.path.read_bytes()
        source_sha256 = _sha256_file(entry.path)
        for parent_id, records in by_parent.items():
            if _actual_by_proof(records):
                actual_by_parents.add(parent_id)
            candidates.extend(
                _parent_candidates(
                    records,
                    module_assignments[parent_id],
                    entry.path,
                    entry.project_file,
                    source_bytes,
                    source_sha256,
                    max_state_characters=max_state_characters,
                    max_state_utf8_bytes=max_state_utf8_bytes,
                )
            )

    one_per_proof = _choose_one_location_per_proof(candidates, seed)
    selected = _select_proofs(one_per_proof, count, seed)
    output_file = output_file.expanduser().resolve()
    summary_file = summary_file.expanduser().resolve()
    report_file = report_file.expanduser().resolve()
    _write_jsonl(output_file, selected)

    split_counts = Counter(location["split"] for location in selected)
    selected_after_by = sum(
        bool(location["transition_boundary"]["after_by"]) for location in selected
    )
    summary = {
        "schema_version": ORIGINAL_TRANSITION_SCHEMA_VERSION,
        "state": "ready",
        "method": {
            "source": "original completed Mathlib proofs",
            "locations_per_proof": 1,
            "candidates_per_location": 5,
            "selection_observes_reprover_outputs": False,
            "seed": seed,
        },
        "counts": {
            "assigned_proofs": len(assignments),
            "actual_by_proofs": len(actual_by_parents),
            "eligible_proofs": len(one_per_proof),
            "eligible_boundaries": len(candidates),
            "selected_locations": len(selected),
            "selected_after_by": selected_after_by,
            "selected_later": len(selected) - selected_after_by,
            "splits": {split: split_counts[split] for split in SPLITS},
        },
        "source": {
            "manifest": str(manifest_file.expanduser().resolve()),
            "manifest_fingerprint": manifest.fingerprint,
            "shard_root": str(root),
            "assignments": str(assignments_file.expanduser().resolve()),
            "assignments_sha256": _sha256_file(assignments_file),
        },
        "outputs": {
            "checkpoints": str(output_file),
            "checkpoints_sha256": _sha256_file(output_file),
            "report": str(report_file),
        },
    }
    _atomic_write_json(summary_file, summary)
    _atomic_write_text(report_file, _render_report(summary))
    return summary


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("prepare")
    prepare.add_argument("--manifest", type=Path, required=True)
    prepare.add_argument("--input", type=Path, default=DEFAULT_SHARD_OUTPUT)
    prepare.add_argument("--assignments", type=Path, default=DEFAULT_SPLIT_ASSIGNMENTS)
    prepare.add_argument("--directory", type=Path, default=DEFAULT_ORIGINAL_TRANSITION_DIRECTORY)
    count_group = prepare.add_mutually_exclusive_group()
    count_group.add_argument("--count", type=int, default=200)
    count_group.add_argument(
        "--all-eligible",
        action="store_true",
        help="select one fixed-seed location from every eligible `by` proof",
    )
    prepare.add_argument("--seed", default=DEFAULT_ORIGINAL_TRANSITION_SEED)
    prepare.add_argument("--max-state-characters", type=int, default=4000)
    prepare.add_argument("--max-state-utf8-bytes", type=int, default=2299)
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.command != "prepare":
        raise AssertionError(args.command)
    directory = args.directory.expanduser().resolve()
    summary = prepare_original_transition_locations(
        args.manifest,
        args.input,
        args.assignments,
        directory / "checkpoints.jsonl",
        directory / "preparation.json",
        PROJECT_ROOT / "reports" / f"{directory.name}.md",
        count=None if args.all_eligible else args.count,
        seed=args.seed,
        max_state_characters=args.max_state_characters,
        max_state_utf8_bytes=args.max_state_utf8_bytes,
    )
    counts = summary["counts"]
    print(
        "Original-proof transition locations prepared: "
        f"{counts['selected_locations']} locations from "
        f"{counts['eligible_proofs']} eligible proofs"
    )
    print(
        f"  after `by`: {counts['selected_after_by']}; "
        f"later boundaries: {counts['selected_later']}"
    )
    for split in SPLITS:
        print(f"  {split}: {counts['splits'][split]}")
    print(f"Checkpoints: {directory / 'checkpoints.jsonl'}")
    print(f"Summary: {directory / 'preparation.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

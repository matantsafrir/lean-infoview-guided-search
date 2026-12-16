"""Parallel, restartable evaluation for large ReProver proposal sets."""

from __future__ import annotations

from collections import defaultdict
import json
import math
from pathlib import Path
from typing import Any

from infoview_data.reprover_pilot import (
    _read_jsonl,
    _write_jsonl,
    reanalyze_reprover_results,
)
from infoview_data.shards import _atomic_write_json, _sha256_file


REPROVER_EVALUATION_PLAN_VERSION = "1.0.0"


def _unique_by(records: list[dict[str, Any]], field: str) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for record in records:
        value = record.get(field)
        if not isinstance(value, str) or not value:
            raise ValueError(f"Record is missing a nonempty {field}")
        if value in indexed:
            raise ValueError(f"Duplicate {field}: {value}")
        indexed[value] = record
    return indexed


def partition_reprover_evaluation(
    checkpoints_file: Path,
    proposals_file: Path,
    output_dir: Path,
    *,
    part_count: int = 16,
    lean_batch_size: int = 50,
    per_batch_overhead: int = 200,
) -> dict[str, Any]:
    """Group proposals by Mathlib file and balance whole files across parts."""
    checkpoints = _read_jsonl(checkpoints_file)
    proposals = _read_jsonl(proposals_file)
    checkpoints_by_id = _unique_by(checkpoints, "checkpoint_id")
    _unique_by(proposals, "proposal_id")
    if lean_batch_size <= 0 or per_batch_overhead < 0:
        raise ValueError("Batch size must be positive and overhead nonnegative")

    proposals_by_checkpoint: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for proposal in proposals:
        checkpoint = checkpoints_by_id.get(proposal.get("checkpoint_id"))
        if checkpoint is None:
            raise ValueError(
                f"Proposal references unknown checkpoint {proposal.get('checkpoint_id')}"
            )
        if proposal.get("parent_id") != checkpoint.get("parent_id"):
            raise ValueError("Proposal parent does not match its checkpoint")
        proposals_by_checkpoint[checkpoint["checkpoint_id"]].append(proposal)
    if set(proposals_by_checkpoint) != set(checkpoints_by_id):
        missing = sorted(set(checkpoints_by_id) - set(proposals_by_checkpoint))
        raise ValueError(f"Checkpoints without proposals: {missing[:5]}")

    files: dict[str, dict[str, Any]] = {}
    for checkpoint in checkpoints:
        source_file = checkpoint["source"]["file"]
        group = files.setdefault(
            source_file,
            {"source_file": source_file, "checkpoints": [], "proposals": []},
        )
        group["checkpoints"].append(checkpoint)
        group["proposals"].extend(proposals_by_checkpoint[checkpoint["checkpoint_id"]])
    if not 1 <= part_count <= len(files):
        raise ValueError("Part count must be between one and the source-file count")

    for group in files.values():
        proposal_count = len(group["proposals"])
        batch_count = math.ceil(proposal_count / lean_batch_size)
        group["estimated_work_units"] = (
            proposal_count + batch_count * per_batch_overhead
        )

    parts = [
        {
            "index": index,
            "groups": [],
            "checkpoints": 0,
            "proposals": 0,
            "estimated_work_units": 0,
        }
        for index in range(part_count)
    ]
    ordered_groups = sorted(
        files.values(),
        key=lambda group: (-group["estimated_work_units"], group["source_file"]),
    )
    for group in ordered_groups:
        destination = min(
            parts,
            key=lambda part: (
                part["estimated_work_units"],
                part["proposals"],
                part["index"],
            ),
        )
        destination["groups"].append(group)
        destination["checkpoints"] += len(group["checkpoints"])
        destination["proposals"] += len(group["proposals"])
        destination["estimated_work_units"] += group["estimated_work_units"]

    destination_root = output_dir.expanduser().resolve()
    destination_root.mkdir(parents=True, exist_ok=True)
    width = max(2, len(str(part_count - 1)))
    plan_parts = []
    for part in parts:
        part_name = f"part-{part['index']:0{width}d}"
        part_dir = destination_root / part_name
        part_checkpoints = [
            checkpoint
            for group in sorted(part["groups"], key=lambda item: item["source_file"])
            for checkpoint in group["checkpoints"]
        ]
        part_proposals = [
            proposal
            for group in sorted(part["groups"], key=lambda item: item["source_file"])
            for proposal in group["proposals"]
        ]
        checkpoints_path = part_dir / "checkpoints.jsonl"
        proposals_path = part_dir / "proposals.jsonl"
        _write_jsonl(checkpoints_path, part_checkpoints)
        _write_jsonl(proposals_path, part_proposals)
        plan_parts.append(
            {
                "index": part["index"],
                "directory": part_name,
                "source_files": sorted(
                    group["source_file"] for group in part["groups"]
                ),
                "checkpoints": len(part_checkpoints),
                "proposals": len(part_proposals),
                "estimated_work_units": part["estimated_work_units"],
                "checkpoints_sha256": _sha256_file(checkpoints_path),
                "proposals_sha256": _sha256_file(proposals_path),
            }
        )

    plan = {
        "schema_version": REPROVER_EVALUATION_PLAN_VERSION,
        "state": "ready",
        "source": {
            "checkpoints": str(checkpoints_file),
            "checkpoints_sha256": _sha256_file(checkpoints_file),
            "proposals": str(proposals_file),
            "proposals_sha256": _sha256_file(proposals_file),
        },
        "part_count": part_count,
        "lean_batch_size": lean_batch_size,
        "per_batch_overhead": per_batch_overhead,
        "totals": {
            "source_files": len(files),
            "checkpoints": len(checkpoints),
            "proposals": len(proposals),
        },
        "parts": plan_parts,
    }
    _atomic_write_json(destination_root / "plan.json", plan)
    return plan


def merge_reprover_evaluation(
    checkpoints_file: Path,
    proposals_file: Path,
    parts_dir: Path,
    results_file: Path,
    summary_file: Path,
    report_file: Path,
) -> dict[str, Any]:
    """Validate and merge all evaluation parts in original proposal order."""
    plan_path = parts_dir.expanduser().resolve() / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("schema_version") != REPROVER_EVALUATION_PLAN_VERSION:
        raise ValueError("Unsupported ReProver evaluation plan version")
    if plan["source"]["checkpoints_sha256"] != _sha256_file(checkpoints_file):
        raise ValueError("Checkpoint file changed after partitioning")
    if plan["source"]["proposals_sha256"] != _sha256_file(proposals_file):
        raise ValueError("Proposal file changed after partitioning")

    proposals = _read_jsonl(proposals_file)
    proposal_ids = [proposal["proposal_id"] for proposal in proposals]
    if len(proposal_ids) != len(set(proposal_ids)):
        raise ValueError("Source proposals contain duplicate IDs")
    results_by_id: dict[str, dict[str, Any]] = {}
    for part in plan["parts"]:
        part_dir = parts_dir.expanduser().resolve() / part["directory"]
        checkpoints_path = part_dir / "checkpoints.jsonl"
        proposals_path = part_dir / "proposals.jsonl"
        results_path = part_dir / "results.jsonl"
        if _sha256_file(checkpoints_path) != part["checkpoints_sha256"]:
            raise ValueError(f"Checkpoint part changed: {part['directory']}")
        if _sha256_file(proposals_path) != part["proposals_sha256"]:
            raise ValueError(f"Proposal part changed: {part['directory']}")
        part_proposals = _read_jsonl(proposals_path)
        part_results = _read_jsonl(results_path)
        if [item["proposal_id"] for item in part_results] != [
            item["proposal_id"] for item in part_proposals
        ]:
            raise ValueError(f"Result mismatch in {part['directory']}")
        system_errors = [
            result for result in part_results if result.get("system_error") is not None
        ]
        if system_errors:
            raise ValueError(
                f"{part['directory']} contains {len(system_errors)} system errors"
            )
        for result in part_results:
            proposal_id = result["proposal_id"]
            if proposal_id in results_by_id:
                raise ValueError(f"Duplicate result ID: {proposal_id}")
            results_by_id[proposal_id] = result
    if set(results_by_id) != set(proposal_ids):
        missing = sorted(set(proposal_ids) - set(results_by_id))
        unexpected = sorted(set(results_by_id) - set(proposal_ids))
        raise ValueError(
            f"Merged result coverage mismatch; missing={missing[:5]}, "
            f"unexpected={unexpected[:5]}"
        )

    _write_jsonl(results_file, [results_by_id[item] for item in proposal_ids])
    return reanalyze_reprover_results(
        checkpoints_file,
        proposals_file,
        results_file,
        summary_file,
        report_file,
    )


def combine_reprover_runs(
    checkpoints_file: Path,
    run_directories: list[Path],
    proposals_file: Path,
    results_file: Path,
    summary_file: Path,
    report_file: Path,
) -> dict[str, Any]:
    """Combine complete, disjoint runs under one authoritative checkpoint list."""
    checkpoints = _read_jsonl(checkpoints_file)
    checkpoint_ids = [checkpoint["checkpoint_id"] for checkpoint in checkpoints]
    if len(checkpoint_ids) != len(set(checkpoint_ids)):
        raise ValueError("Full checkpoint list contains duplicate IDs")
    checkpoint_by_id = {item["checkpoint_id"]: item for item in checkpoints}

    proposals_by_checkpoint: dict[str, list[dict[str, Any]]] = defaultdict(list)
    results_by_id: dict[str, dict[str, Any]] = {}
    seen_run_checkpoints = set()
    for run_directory in run_directories:
        run_dir = run_directory.expanduser().resolve()
        run_checkpoints = _read_jsonl(run_dir / "checkpoints.jsonl")
        run_proposals = _read_jsonl(run_dir / "proposals.jsonl")
        run_results = _read_jsonl(run_dir / "results.jsonl")
        run_checkpoint_ids = {item["checkpoint_id"] for item in run_checkpoints}
        overlap = seen_run_checkpoints & run_checkpoint_ids
        if overlap:
            raise ValueError(f"ReProver runs overlap at {sorted(overlap)[:5]}")
        seen_run_checkpoints |= run_checkpoint_ids
        for checkpoint in run_checkpoints:
            authoritative = checkpoint_by_id.get(checkpoint["checkpoint_id"])
            if authoritative is None:
                raise ValueError("Run contains a checkpoint outside the full list")
            if (
                authoritative["parent_id"] != checkpoint["parent_id"]
                or authoritative["source"]["prefix_sha256"]
                != checkpoint["source"]["prefix_sha256"]
            ):
                raise ValueError("Run checkpoint differs from the full list")
        if [item["proposal_id"] for item in run_results] != [
            item["proposal_id"] for item in run_proposals
        ]:
            raise ValueError(f"Proposal/result mismatch in {run_dir}")
        for proposal, result in zip(run_proposals, run_results, strict=True):
            if proposal["checkpoint_id"] not in run_checkpoint_ids:
                raise ValueError("Proposal references a checkpoint outside its run")
            proposals_by_checkpoint[proposal["checkpoint_id"]].append(proposal)
            if proposal["proposal_id"] in results_by_id:
                raise ValueError("Duplicate proposal across ReProver runs")
            results_by_id[proposal["proposal_id"]] = result

    if seen_run_checkpoints != set(checkpoint_ids):
        missing = sorted(set(checkpoint_ids) - seen_run_checkpoints)
        raise ValueError(f"Full ReProver run is missing checkpoints: {missing[:5]}")

    proposals = []
    for checkpoint_id in checkpoint_ids:
        checkpoint_proposals = sorted(
            proposals_by_checkpoint[checkpoint_id], key=lambda item: item["rank"]
        )
        if [item["rank"] for item in checkpoint_proposals] != [1, 2, 3, 4, 5]:
            raise ValueError(f"Checkpoint {checkpoint_id} does not have ranks 1-5")
        proposals.extend(checkpoint_proposals)
    proposal_ids = [proposal["proposal_id"] for proposal in proposals]
    if set(proposal_ids) != set(results_by_id):
        raise ValueError("Combined proposal and result IDs differ")

    _write_jsonl(proposals_file, proposals)
    _write_jsonl(results_file, [results_by_id[item] for item in proposal_ids])
    return reanalyze_reprover_results(
        checkpoints_file,
        proposals_file,
        results_file,
        summary_file,
        report_file,
    )

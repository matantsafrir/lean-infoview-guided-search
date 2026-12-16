"""Clean ReProver transition pilot with same-path Lean verification."""

from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess
from typing import Any, Callable

from infoview_data.cursorize import PrefixQuery, _server_incremental_groups
from infoview_data.extract import LEAN_PROJECT, PROJECT_ROOT
from infoview_data.reprover_pilot import (
    _build_attempt,
    _mathlib_revision,
    _normalize_attempt_response,
    _read_jsonl,
    _write_jsonl,
    classify_attempt,
)
from infoview_data.shards import (
    _atomic_write_json,
    _atomic_write_text,
    _sha256_file,
)
from infoview_data.training import render_training_target
from infoview_data.transition_audit import (
    ACCEPTED_CLOSED,
    ACCEPTED_OPEN,
    ERROR_CATEGORIES,
    LABELS,
    SPLITS,
    compare_goal_states,
)


TRANSITION_SCHEMA_VERSION = "1.0.0"
DEFAULT_TRANSITION_PILOT_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "reprover_transition_pilot"
)
DEFAULT_TRANSITION_PILOT_CHECKPOINTS = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "checkpoints.jsonl"
)
DEFAULT_TRANSITION_PILOT_TRAIN_CHECKPOINTS = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "checkpoints_train.jsonl"
)
DEFAULT_TRANSITION_PILOT_HELDOUT_CHECKPOINTS = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "checkpoints_heldout.jsonl"
)
DEFAULT_TRANSITION_PILOT_BEAM_PROPOSALS = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "beam_proposals.jsonl"
)
DEFAULT_TRANSITION_PILOT_PROPOSALS = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "proposals.jsonl"
)
DEFAULT_TRANSITION_PILOT_RESULTS = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "results.jsonl"
)
DEFAULT_TRANSITION_PILOT_PREPARATION = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "preparation.json"
)
DEFAULT_TRANSITION_PILOT_COMBINATION = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "proposal_combination.json"
)
DEFAULT_TRANSITION_PILOT_SUMMARY = (
    DEFAULT_TRANSITION_PILOT_DIRECTORY / "summary.json"
)
DEFAULT_TRANSITION_PILOT_REPORT = (
    PROJECT_ROOT / "reports" / "reprover_transition_pilot.md"
)

TransitionEvaluator = Callable[
    [list[dict[str, Any]], int], list[dict[str, Any]]
]


def _counter_dict(counter: Counter[Any]) -> dict[str, int]:
    return {str(key): counter[key] for key in sorted(counter, key=str)}


def _is_after_by(checkpoint: dict[str, Any]) -> bool:
    return checkpoint.get("cursor", {}).get("token_text") == "by"


def _is_valid_transition_boundary(checkpoint: dict[str, Any]) -> bool:
    """Accept legacy post-`by` states or explicitly validated original states."""
    if _is_after_by(checkpoint):
        return True
    boundary = checkpoint.get("transition_boundary", {})
    return (
        boundary.get("validated") is True
        and boundary.get("method")
        == "original_mathlib_complete_tactic_boundary_v1"
    )


def prepare_reprover_transition_pilot(
    source_directory: Path,
    output_directory: Path = DEFAULT_TRANSITION_PILOT_DIRECTORY,
) -> dict[str, Any]:
    """Select unambiguous post-`by` checkpoints and their saved beam proposals."""
    source_directory = source_directory.expanduser().resolve()
    checkpoints_file = source_directory / "checkpoints.jsonl"
    proposals_file = source_directory / "proposals.jsonl"
    for path in (checkpoints_file, proposals_file):
        if not path.is_file():
            raise ValueError(f"Missing ReProver source artifact: {path}")

    all_checkpoints = _read_jsonl(checkpoints_file)
    selected = [checkpoint for checkpoint in all_checkpoints if _is_after_by(checkpoint)]
    if not selected:
        raise ValueError("No checkpoints immediately after `by` were found")
    selected_ids = {checkpoint["checkpoint_id"] for checkpoint in selected}
    beam_proposals = [
        {**proposal, "candidate_source": "existing_beam"}
        for proposal in _read_jsonl(proposals_file)
        if proposal.get("checkpoint_id") in selected_ids
    ]
    proposals_per_checkpoint = Counter(
        proposal["checkpoint_id"] for proposal in beam_proposals
    )
    missing = selected_ids - set(proposals_per_checkpoint)
    if missing:
        raise ValueError(f"Selected checkpoints without proposals: {sorted(missing)[:5]}")

    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    train = [checkpoint for checkpoint in selected if checkpoint["split"] == "train"]
    heldout = [
        checkpoint
        for checkpoint in selected
        if checkpoint["split"] in {"validation", "test"}
    ]
    checkpoints_output = output_directory / "checkpoints.jsonl"
    train_output = output_directory / "checkpoints_train.jsonl"
    heldout_output = output_directory / "checkpoints_heldout.jsonl"
    beam_output = output_directory / "beam_proposals.jsonl"
    _write_jsonl(checkpoints_output, selected)
    _write_jsonl(train_output, train)
    _write_jsonl(heldout_output, heldout)
    _write_jsonl(beam_output, beam_proposals)

    splits = Counter(checkpoint["split"] for checkpoint in selected)
    parents = {
        split: {
            checkpoint["parent_id"]
            for checkpoint in selected
            if checkpoint["split"] == split
        }
        for split in SPLITS
    }
    summary = {
        "schema_version": TRANSITION_SCHEMA_VERSION,
        "state": "ready",
        "selection": {
            "rule": "cursor token is exactly `by`",
            "reason": "a completion after `by` is unambiguously a new tactic",
        },
        "source": {
            "directory": str(source_directory),
            "checkpoints": str(checkpoints_file),
            "checkpoints_sha256": _sha256_file(checkpoints_file),
            "proposals": str(proposals_file),
            "proposals_sha256": _sha256_file(proposals_file),
        },
        "counts": {
            "checkpoints": len(selected),
            "beam_proposals": len(beam_proposals),
            "proposals_per_checkpoint": _counter_dict(
                Counter(proposals_per_checkpoint.values())
            ),
            "splits": {
                split: {
                    "checkpoints": splits[split],
                    "parents": len(parents[split]),
                }
                for split in SPLITS
            },
        },
        "outputs": {
            "checkpoints": str(checkpoints_output),
            "train_checkpoints": str(train_output),
            "heldout_checkpoints": str(heldout_output),
            "beam_proposals": str(beam_output),
        },
    }
    _atomic_write_json(output_directory / "preparation.json", summary)
    return summary


def combine_reprover_transition_proposals(
    checkpoints_file: Path,
    proposal_files: list[Path],
    output_file: Path = DEFAULT_TRANSITION_PILOT_PROPOSALS,
    summary_file: Path = DEFAULT_TRANSITION_PILOT_COMBINATION,
) -> dict[str, Any]:
    """Combine proposal runs and remove exact tactic duplicates per checkpoint."""
    if not proposal_files:
        raise ValueError("At least one proposal file is required")
    checkpoints = _read_jsonl(checkpoints_file)
    checkpoint_ids = [checkpoint["checkpoint_id"] for checkpoint in checkpoints]
    if len(checkpoint_ids) != len(set(checkpoint_ids)):
        raise ValueError("Transition checkpoints contain duplicate IDs")
    allowed = set(checkpoint_ids)
    by_checkpoint: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_ids = set()
    source_counts: Counter[str] = Counter()
    duplicate_tactics: Counter[str] = Counter()

    for path in proposal_files:
        default_source = path.stem
        for proposal in _read_jsonl(path):
            checkpoint_id = proposal.get("checkpoint_id")
            if checkpoint_id not in allowed:
                raise ValueError(
                    f"Proposal references a non-pilot checkpoint: {checkpoint_id}"
                )
            proposal_id = proposal.get("proposal_id")
            if proposal_id in seen_ids:
                raise ValueError(f"Duplicate proposal ID across runs: {proposal_id}")
            seen_ids.add(proposal_id)
            source = proposal.get("candidate_source") or (
                proposal.get("proposal_namespace") or default_source
            )
            proposal = {**proposal, "candidate_source": source}
            by_checkpoint[checkpoint_id].append(proposal)
            source_counts[source] += 1

    combined = []
    retained_sources: Counter[str] = Counter()
    for checkpoint_id in checkpoint_ids:
        candidates = by_checkpoint.get(checkpoint_id, [])
        if not candidates:
            raise ValueError(f"Checkpoint has no proposals: {checkpoint_id}")
        seen_tactics = set()
        combined_rank = 0
        for proposal in candidates:
            tactic = proposal.get("tactic", "")
            if tactic in seen_tactics:
                duplicate_tactics[proposal["candidate_source"]] += 1
                continue
            seen_tactics.add(tactic)
            combined_rank += 1
            combined.append({**proposal, "combined_rank": combined_rank})
            retained_sources[proposal["candidate_source"]] += 1

    _write_jsonl(output_file, combined)
    summary = {
        "schema_version": TRANSITION_SCHEMA_VERSION,
        "state": "ready",
        "counts": {
            "checkpoints": len(checkpoints),
            "input_proposals": sum(source_counts.values()),
            "retained_proposals": len(combined),
            "removed_exact_tactic_duplicates": sum(duplicate_tactics.values()),
            "input_by_source": _counter_dict(source_counts),
            "retained_by_source": _counter_dict(retained_sources),
            "duplicates_by_source": _counter_dict(duplicate_tactics),
        },
        "source": {
            "checkpoints": str(checkpoints_file),
            "checkpoints_sha256": _sha256_file(checkpoints_file),
            "proposal_files": [
                {"path": str(path), "sha256": _sha256_file(path)}
                for path in proposal_files
            ],
        },
        "output": {
            "proposals": str(output_file),
            "proposals_sha256": _sha256_file(output_file),
        },
    }
    _atomic_write_json(summary_file, summary)
    return summary


def derive_transition_outcome(
    tactic: str,
    before_output: dict[str, Any] | None,
    after_output: dict[str, Any] | None,
    system_error: str | None = None,
) -> dict[str, Any]:
    """Derive the four-way outcome from a same-path Lean transition."""
    if before_output is None:
        return {
            "outcome_label": None,
            "reprover_analysis": {"category": "system_error"},
            "goal_comparison": None,
            "reason": "missing before-state response",
        }
    analysis = classify_attempt(tactic, after_output, system_error)
    category = analysis["category"]
    comparison = None
    if category in ERROR_CATEGORIES:
        label = "error"
    elif category == ACCEPTED_CLOSED:
        label = "closed"
    elif category == ACCEPTED_OPEN:
        comparison = compare_goal_states(
            before_output.get("goals", []),
            (after_output or {}).get("goals", []),
        )
        label = (
            "unchanged"
            if comparison["printer_normalized_equal"]
            else "changed_open"
        )
    else:
        label = None
    return {
        "outcome_label": label,
        "reprover_analysis": analysis,
        "goal_comparison": comparison,
    }


def _build_transition_attempt(
    checkpoint: dict[str, Any], proposal: dict[str, Any]
) -> dict[str, Any]:
    attempt = _build_attempt(checkpoint, proposal)
    attempt["_prefix_cursor"] = checkpoint["cursor"]["file_byte_offset"]
    return attempt


def _evaluate_transition_batch(
    batch: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    groups = []
    for attempt in batch:
        source_bytes = attempt["_source_bytes"]
        prefix_cursor = attempt["_prefix_cursor"]
        if not 0 <= prefix_cursor < len(source_bytes):
            raise ValueError("Transition attempt did not append any source text")
        common = {
            "declaration": {},
            "source_bytes": source_bytes,
            "declaration_start": attempt["_declaration_start"],
            "declaration_end": len(source_bytes),
            "declaration_id": attempt["proposal_id"],
            "token_index": 0,
            "token": None,
            "cursor_kind": "completion",
        }
        groups.append(
            [
                PrefixQuery(cursor_byte=prefix_cursor, **common),
                PrefixQuery(cursor_byte=len(source_bytes), **common),
            ]
        )
    try:
        responses = _server_incremental_groups(groups, LEAN_PROJECT)
    except Exception as error:
        if len(batch) == 1:
            return [{"system_error": f"{type(error).__name__}: {error}"}]
        middle = len(batch) // 2
        return _evaluate_transition_batch(batch[:middle]) + _evaluate_transition_batch(
            batch[middle:]
        )

    evaluated = []
    for index, attempt in enumerate(batch):
        before_raw = responses[2 * index]
        after_raw = responses[2 * index + 1]
        evaluated.append(
            {
                "before_lean_output": _normalize_attempt_response(
                    before_raw[0],
                    before_raw[1],
                    attempt["_source_bytes"],
                    attempt["_declaration_start"],
                ),
                "after_lean_output": _normalize_attempt_response(
                    after_raw[0],
                    after_raw[1],
                    attempt["_source_bytes"],
                    attempt["_declaration_start"],
                ),
                "system_error": None,
            }
        )
    return evaluated


def _default_transition_evaluation(
    attempts: list[dict[str, Any]],
    batch_size: int,
) -> list[dict[str, Any]]:
    if os.environ.get("INFOVIEW_SKIP_LEAN_BUILD") == "1":
        executable = LEAN_PROJECT / ".lake" / "build" / "bin" / "incremental_prefix_extract"
        if not executable.is_file():
            raise ValueError(
                "INFOVIEW_SKIP_LEAN_BUILD=1 but incremental_prefix_extract is missing"
            )
    else:
        subprocess.run(
            ["lake", "build", "incremental_prefix_extract"],
            cwd=LEAN_PROJECT,
            check=True,
        )

    by_source: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    for index, attempt in enumerate(attempts):
        by_source[attempt.get("_source_file", "")].append((index, attempt))
    batches: list[tuple[list[int], list[dict[str, Any]]]] = []
    for source_file in sorted(by_source):
        source_attempts = by_source[source_file]
        for offset in range(0, len(source_attempts), batch_size):
            chunk = source_attempts[offset : offset + batch_size]
            batches.append(
                ([index for index, _ in chunk], [attempt for _, attempt in chunk])
            )
    workers = min(
        max(int(os.environ.get("INFOVIEW_LEAN_WORKERS", "4")), 1),
        len(batches),
    )
    print(
        f"Checking {len(attempts)} same-path transitions in {len(batches)} "
        f"Lean batches with {workers} workers",
        flush=True,
    )
    results: list[dict[str, Any] | None] = [None] * len(attempts)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_evaluate_transition_batch, batch): indices
            for indices, batch in batches
        }
        completed = 0
        for future in as_completed(futures):
            indices = futures[future]
            values = future.result()
            if len(values) != len(indices):
                raise ValueError("Transition evaluator returned the wrong batch size")
            for index, value in zip(indices, values, strict=True):
                results[index] = value
            completed += 1
            print(
                f"Lean transition evaluation completed {completed}/{len(batches)} batches",
                flush=True,
            )
    if any(result is None for result in results):
        raise ValueError("Lean transition evaluation left missing responses")
    return [result for result in results if result is not None]


def evaluate_reprover_transitions(
    checkpoints_file: Path,
    proposals_file: Path,
    results_file: Path,
    summary_file: Path,
    report_file: Path,
    *,
    lean_batch_size: int = 20,
    evaluator: TransitionEvaluator | None = None,
) -> dict[str, Any]:
    """Re-evaluate prefix and proposal through one Lean path and label outcomes."""
    checkpoints_list = _read_jsonl(checkpoints_file)
    checkpoints = {
        checkpoint["checkpoint_id"]: checkpoint for checkpoint in checkpoints_list
    }
    proposals = _read_jsonl(proposals_file)
    attempts = []
    for proposal in proposals:
        checkpoint = checkpoints.get(proposal.get("checkpoint_id"))
        if checkpoint is None:
            raise ValueError("Transition proposal references an unknown checkpoint")
        if not _is_valid_transition_boundary(checkpoint):
            raise ValueError(
                "Checkpoint is neither immediately after `by` nor an explicitly "
                "validated original-proof boundary: "
                f"{checkpoint['checkpoint_id']}"
            )
        attempts.append(_build_transition_attempt(checkpoint, proposal))

    evaluate = evaluator or _default_transition_evaluation
    responses = evaluate(attempts, lean_batch_size)
    if len(responses) != len(attempts):
        raise ValueError("Transition evaluator returned the wrong number of responses")
    lean_environment = {
        "toolchain": (LEAN_PROJECT / "lean-toolchain").read_text().strip(),
        "mathlib_revision": _mathlib_revision(),
    }
    results = []
    for attempt, response in zip(attempts, responses, strict=True):
        checkpoint = attempt["checkpoint"]
        before = response.get("before_lean_output")
        after = response.get("after_lean_output")
        system_error = response.get("system_error")
        outcome = derive_transition_outcome(
            attempt["tactic"], before, after, system_error
        )
        saved_comparison = None
        if before is not None:
            saved_comparison = compare_goal_states(
                checkpoint["original_lean_output"]["goals"],
                before.get("goals", []),
            )
        initial_code = checkpoint.get("initial_code")
        attempted_code = None
        if isinstance(initial_code, str):
            attempted_code = (
                initial_code
                + checkpoint["source"]["continuation_separator"]
                + attempt["tactic"]
            )
        result = {
                "schema_version": TRANSITION_SCHEMA_VERSION,
                "proposal_id": attempt["proposal_id"],
                "checkpoint_id": attempt["checkpoint_id"],
                "parent_id": attempt["parent_id"],
                "split": checkpoint["split"],
                "area": checkpoint["area"],
                "phase": checkpoint["phase"],
                "rank": attempt.get("rank"),
                "combined_rank": attempt.get("combined_rank"),
                "tactic": attempt["tactic"],
                "candidate_source": attempt.get("candidate_source", "unknown"),
                "before_lean_output": before,
                "after_lean_output": after,
                "initial_code": initial_code,
                "initial_state": (
                    checkpoint.get("initial_state")
                    if checkpoint.get("initial_state") is not None
                    else (
                        render_training_target(before)
                        if before is not None
                        else None
                    )
                ),
                "attempted_code": attempted_code,
                "after_state": (
                    render_training_target(after) if after is not None else None
                ),
                "saved_before_matches_recheck": saved_comparison,
                "outcome": outcome,
                "attempted_source_sha256": attempt["attempted_source_sha256"],
                "lean_environment": lean_environment,
                "system_error": system_error,
            }
        results.append(result)
    _write_jsonl(results_file, results)
    return summarize_reprover_transitions(
        checkpoints_file,
        proposals_file,
        results_file,
        summary_file,
        report_file,
    )


def _render_transition_report(summary: dict[str, Any]) -> str:
    original_locations = summary["counts"].get("original_proof_locations", 0)
    if original_locations:
        description = (
            "Each location was frozen from an original completed Mathlib proof "
            "before ReProver generated tactics. Lean evaluated the before-state "
            "and attempted after-state incrementally through the same extraction "
            "path."
        )
    else:
        description = (
            "Every candidate begins immediately after `by`. Lean evaluated the "
            "before-state and attempted after-state incrementally through the same "
            "extraction path."
        )
    lines = [
        "# Clean ReProver transition pilot",
        "",
        description,
        "",
        f"- Checkpoints: {summary['counts']['checkpoints']:,}",
        f"- Proposals: {summary['counts']['proposals']:,}",
        f"- System errors: {summary['counts']['system_errors']:,}",
        "",
        "| Split | Error | Unchanged | Changed/open | Closed |",
        "|---|---:|---:|---:|---:|",
    ]
    for split in SPLITS:
        values = summary["splits"][split]
        lines.append(
            f"| {split} | {values.get('error', 0):,} | "
            f"{values.get('unchanged', 0):,} | "
            f"{values.get('changed_open', 0):,} | "
            f"{values.get('closed', 0):,} |"
        )
    lines.extend(
        [
            "",
            "## Overall labels",
            "",
        ]
    )
    for label in LABELS:
        lines.append(f"- `{label}`: {summary['counts']['labels'].get(label, 0):,}")
    lines.extend(
        [
            "",
            "The natural label distribution is preserved in these results. A "
            "later probe plan may create a balanced training view without "
            "changing the natural test distribution.",
            "",
        ]
    )
    return "\n".join(lines)


def summarize_reprover_transitions(
    checkpoints_file: Path,
    proposals_file: Path,
    results_file: Path,
    summary_file: Path,
    report_file: Path,
) -> dict[str, Any]:
    checkpoints = _read_jsonl(checkpoints_file)
    proposals = _read_jsonl(proposals_file)
    results = _read_jsonl(results_file)
    if [result["proposal_id"] for result in results] != [
        proposal["proposal_id"] for proposal in proposals
    ]:
        raise ValueError("Transition result order does not match proposals")
    labels: Counter[str] = Counter()
    splits: dict[str, Counter[str]] = {split: Counter() for split in SPLITS}
    sources: dict[str, Counter[str]] = defaultdict(Counter)
    system_errors = 0
    saved_before_mismatches = 0
    original_proof_locations = sum(
        checkpoint.get("transition_boundary", {}).get("method")
        == "original_mathlib_complete_tactic_boundary_v1"
        for checkpoint in checkpoints
    )
    for result in results:
        label = result.get("outcome", {}).get("outcome_label")
        if result.get("system_error") is not None:
            system_errors += 1
        elif label not in LABELS:
            raise ValueError(f"Invalid transition outcome label: {label}")
        else:
            labels[label] += 1
            splits[result["split"]][label] += 1
            sources[result["candidate_source"]][label] += 1
        saved = result.get("saved_before_matches_recheck")
        if saved is not None and not saved["printer_normalized_equal"]:
            saved_before_mismatches += 1

    summary = {
        "schema_version": TRANSITION_SCHEMA_VERSION,
        "state": "complete" if system_errors == 0 else "system_errors",
        "counts": {
            "checkpoints": len(checkpoints),
            "proposals": len(proposals),
            "labels": _counter_dict(labels),
            "system_errors": system_errors,
            "saved_before_mismatches": saved_before_mismatches,
            "original_proof_locations": original_proof_locations,
        },
        "splits": {
            split: _counter_dict(splits[split]) for split in SPLITS
        },
        "candidate_sources": {
            source: _counter_dict(values)
            for source, values in sorted(sources.items())
        },
        "source": {
            "checkpoints": str(checkpoints_file),
            "checkpoints_sha256": _sha256_file(checkpoints_file),
            "proposals": str(proposals_file),
            "proposals_sha256": _sha256_file(proposals_file),
            "results": str(results_file),
            "results_sha256": _sha256_file(results_file),
        },
    }
    _atomic_write_json(summary_file, summary)
    _atomic_write_text(report_file, _render_transition_report(summary))
    return summary


def merge_reprover_transition_evaluation(
    checkpoints_file: Path,
    proposals_file: Path,
    parts_directory: Path,
    results_file: Path,
    summary_file: Path,
    report_file: Path,
) -> dict[str, Any]:
    """Validate and merge parallel same-path transition evaluation parts."""
    parts_directory = parts_directory.expanduser().resolve()
    plan = json.loads((parts_directory / "plan.json").read_text())
    if plan["source"]["checkpoints_sha256"] != _sha256_file(checkpoints_file):
        raise ValueError("Transition checkpoints changed after partitioning")
    if plan["source"]["proposals_sha256"] != _sha256_file(proposals_file):
        raise ValueError("Transition proposals changed after partitioning")
    proposals = _read_jsonl(proposals_file)
    proposal_ids = [proposal["proposal_id"] for proposal in proposals]
    merged: dict[str, dict[str, Any]] = {}
    for part in plan["parts"]:
        part_directory = parts_directory / part["directory"]
        part_proposals = _read_jsonl(part_directory / "proposals.jsonl")
        part_results = _read_jsonl(part_directory / "results.jsonl")
        if [result["proposal_id"] for result in part_results] != [
            proposal["proposal_id"] for proposal in part_proposals
        ]:
            raise ValueError(f"Transition mismatch in {part['directory']}")
        for result in part_results:
            proposal_id = result["proposal_id"]
            if proposal_id in merged:
                raise ValueError(f"Duplicate transition result: {proposal_id}")
            merged[proposal_id] = result
    if set(merged) != set(proposal_ids):
        raise ValueError("Merged transition results do not cover every proposal")
    _write_jsonl(results_file, [merged[proposal_id] for proposal_id in proposal_ids])
    return summarize_reprover_transitions(
        checkpoints_file,
        proposals_file,
        results_file,
        summary_file,
        report_file,
    )

"""Automatically collect theorem proofs from the two Mathlib pilot modules."""

from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from infoview_data.context import DEFAULT_CONTEXT_OUTPUT
from infoview_data.extract import PROJECT_ROOT
from infoview_data.mathlib_pilot import (
    _record,
    build_mathlib_prefix_records,
    prepare_mathlib_catalog,
    write_mathlib_dataset,
)
from infoview_data.cursorize import (
    PrefixQuery,
    TokenRange,
    _server_batch_reference,
)
from infoview_data.validation import validate_canonical_records
from infoview_data.training import EOF_WHITESPACE_MARKER, MISSING_END_MARKER


DEFAULT_STAGE2_RECORDS = (
    PROJECT_ROOT / "data" / "intermediate" / "mathlib_stage2" / "base_prefixes.jsonl"
)
DEFAULT_STAGE2_TRAINING = (
    PROJECT_ROOT / "data" / "processed" / "mathlib_stage2" / "training.jsonl"
)
DEFAULT_STAGE2_SUMMARY = (
    PROJECT_ROOT / "data" / "intermediate" / "mathlib_stage2" / "summary.json"
)

THEOREM_KINDS = {"Lean.Parser.Command.theorem", "lemma"}
REFERENCE_THEOREMS = {
    "subset_iff_notMem",
    "eq_empty_of_isEmpty",
    "Nonempty.eq_univ",
    "imp_forall_iff_forall",
    "dite_mem",
}


def _without_truncation_linter_warnings(
    diagnostics: list[dict[str, str]],
) -> list[dict[str, str]]:
    return [
        diagnostic
        for diagnostic in diagnostics
        if not (
            diagnostic["severity"] == "warning"
            and (
                MISSING_END_MARKER in diagnostic["message"]
                or EOF_WHITESPACE_MARKER in diagnostic["message"]
            )
        )
    ]


def select_stage2_declarations(
    catalog: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Select each single, named theorem/lemma with a parsed proof value."""
    selected = []
    outcomes: Counter[str] = Counter()
    for declaration in catalog:
        proofs = declaration["proofs"]
        if not proofs:
            outcomes["no_value"] += 1
            continue
        if len(proofs) != 1:
            outcomes["multiple_declarations_in_command"] += 1
            continue
        proof = proofs[0]
        if proof["declaration_kind"] not in THEOREM_KINDS:
            outcomes["not_theorem_or_lemma"] += 1
            continue
        if proof["name"] is None:
            outcomes["unnamed"] += 1
            continue
        outcomes["selected"] += 1
        selected.append(
            {
                **declaration,
                "selected_name": proof["name"],
                "proof": proof,
            }
        )
    selected.sort(
        key=lambda declaration: (
            declaration["file"],
            declaration["proof"]["start_byte"],
        )
    )
    if sum(outcomes.values()) != len(catalog):
        raise ValueError("Stage 2 selection did not account for every catalog row")
    return selected, dict(sorted(outcomes.items()))


def validate_stage2_records(
    records: list[dict[str, Any]], selected_count: int
) -> None:
    """Require complete coverage and error-free endpoints for every proof."""
    validate_canonical_records(records)
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[record["declaration"]["id"]].append(record)
        if record["declaration"]["kind"] not in {"theorem", "lemma"}:
            raise ValueError("Stage 2 contains a non-theorem declaration")
        if not record["input"]["context"]:
            raise ValueError("Stage 2 record is missing its Lean source context")
    if len(groups) != selected_count:
        raise ValueError(
            f"Selected {selected_count} declarations but produced {len(groups)} groups"
        )
    for declaration_id, group in groups.items():
        group.sort(key=lambda record: record["cursor"]["index"])
        proof_kinds = {record["declaration"]["proof_kind"] for record in group}
        if len(proof_kinds) != 1 or not proof_kinds <= {
            "simple",
            "equations",
            "where_body",
        }:
            raise ValueError(f"Invalid proof-kind metadata: {declaration_id}")
        completion = group[-1]
        if completion["cursor"].get("kind") != "completion":
            raise ValueError(f"Proof has no completion cursor: {declaration_id}")
        if completion["annotations"]["goal_count"] != 0:
            raise ValueError(
                f"Completed proof still displays a goal: {declaration_id}"
            )
        if completion["annotations"]["error_diagnostic_count"] != 0:
            raise ValueError(f"Completed proof has a Lean error: {declaration_id}")


def summarize_stage2(
    records: list[dict[str, Any]],
    selection: dict[str, int],
) -> dict[str, Any]:
    """Create compact, reproducible extraction statistics."""
    by_declaration: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_declaration[record["declaration"]["id"]].append(record)
    prefix_counts = [
        sum(
            record["cursor"].get("kind", "token") == "token"
            for record in group
        )
        for group in by_declaration.values()
    ]
    token_prefix_records = sum(prefix_counts)
    completion_records = sum(
        record["cursor"].get("kind") == "completion" for record in records
    )
    status_counts = Counter(record["annotations"]["status"] for record in records)
    module_stats: dict[str, dict[str, Any]] = {}
    for module in sorted({record["declaration"]["module"] for record in records}):
        module_records = [
            record for record in records if record["declaration"]["module"] == module
        ]
        module_stats[module] = {
            "declarations": len(
                {record["declaration"]["id"] for record in module_records}
            ),
            "token_prefix_records": sum(
                record["cursor"].get("kind", "token") == "token"
                for record in module_records
            ),
            "completion_records": sum(
                record["cursor"].get("kind") == "completion"
                for record in module_records
            ),
            "records": len(module_records),
            "contexts": len(
                {record["declaration"]["context_id"] for record in module_records}
            ),
        }
    return {
        "schema_version": "1.0.0",
        "dataset": "mathlib_stage2",
        "selection_rule": (
            "one named theorem or lemma with any parsed proof-value form"
        ),
        "modules_scanned": sorted(
            {record["declaration"]["module"] for record in records}
        ),
        "selection": selection,
        "selected_declarations": len(by_declaration),
        "token_prefix_records": token_prefix_records,
        "completion_records": completion_records,
        "records": len(records),
        "contexts_used": len(
            {record["declaration"]["context_id"] for record in records}
        ),
        "proof_kinds": dict(
            sorted(
                Counter(
                    group[0]["declaration"]["proof_kind"]
                    for group in by_declaration.values()
                ).items()
            )
        ),
        "prefixes_per_declaration": (
            {
                "minimum": min(prefix_counts),
                "median": statistics.median(prefix_counts),
                "mean": statistics.fmean(prefix_counts),
                "maximum": max(prefix_counts),
            }
            if prefix_counts
            else {
                "minimum": None,
                "median": None,
                "mean": None,
                "maximum": None,
            }
        ),
        "status_counts": dict(sorted(status_counts.items())),
        "modules": module_stats,
    }


def build_mathlib_stage2(
    canonical_file: Path = DEFAULT_STAGE2_RECORDS,
    training_file: Path = DEFAULT_STAGE2_TRAINING,
    summary_file: Path = DEFAULT_STAGE2_SUMMARY,
    context_dir: Path = DEFAULT_CONTEXT_OUTPUT,
) -> dict[str, Any]:
    """Build the automatically selected two-module Stage 2 dataset."""
    contexts_by_id, catalog = prepare_mathlib_catalog(context_dir)
    declarations, selection = select_stage2_declarations(catalog)
    records = build_mathlib_prefix_records(declarations, contexts_by_id)
    validate_stage2_records(records, len(declarations))
    training_count = write_mathlib_dataset(records, canonical_file, training_file)
    if training_count != len(records):
        raise ValueError("Canonical and training record counts differ")
    summary = summarize_stage2(records, selection)
    destination = summary_file.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return summary


def verify_stage2_reference(
    canonical_file: Path = DEFAULT_STAGE2_RECORDS,
    context_dir: Path = DEFAULT_CONTEXT_OUTPUT,
) -> tuple[int, int, int, int]:
    """Compare representative records with independently reopened documents."""
    records = [
        record
        for record in (
            json.loads(line)
            for line in canonical_file.expanduser().resolve().read_text().splitlines()
            if line.strip()
        )
        if record["declaration"]["name"] in REFERENCE_THEOREMS
        and record["cursor"].get("kind", "token") == "token"
    ]
    context_destination = context_dir.expanduser().resolve()
    contexts = {
        context["id"]: context
        for context in (
            json.loads(line)
            for line in (context_destination / "contexts.jsonl").read_text().splitlines()
            if line.strip()
        )
    }
    grouped_records: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped_records[record["declaration"]["id"]].append(record)
    if {
        group[0]["declaration"]["name"] for group in grouped_records.values()
    } != REFERENCE_THEOREMS:
        raise ValueError("Reference verification theorem coverage is incomplete")

    queries = []
    expected_by_id = {}
    for group in grouped_records.values():
        group.sort(key=lambda record: record["cursor"]["index"])
        first = group[0]
        last = group[-1]
        source_bytes = Path(first["declaration"]["file"]).read_bytes()
        proof_start = (
            first["cursor"]["file_byte_offset"]
            - first["cursor"]["token_end_byte"]
        )
        declaration_start = (
            first["cursor"]["file_byte_offset"]
            - first["cursor"]["declaration_byte_offset"]
        )
        proof_source = source_bytes[
            proof_start : last["cursor"]["file_byte_offset"]
        ].decode()
        declaration = {
            "name": first["declaration"]["name"],
            "kind": first["declaration"]["kind"],
            # Canonical files produced before all-proof extraction contain only
            # `by` proofs and predate the explicit metadata field.
            "proof_kind": first["declaration"].get("proof_kind", "simple"),
            "module": first["declaration"]["module"],
            "file": first["declaration"]["file"],
            "start_line": first["declaration"]["start_line"],
            "proof_source": proof_source,
            "context_id": first["declaration"]["context_id"],
        }
        for record in group:
            query = PrefixQuery(
                declaration=declaration,
                source_bytes=source_bytes,
                declaration_start=declaration_start,
                declaration_end=last["cursor"]["file_byte_offset"],
                declaration_id=record["declaration"]["id"],
                token_index=record["cursor"]["index"],
                token=TokenRange(
                    start_byte=record["cursor"]["token_start_byte"],
                    end_byte=record["cursor"]["token_end_byte"],
                ),
                cursor_byte=record["cursor"]["file_byte_offset"],
            )
            queries.append(query)
            expected_by_id[record["id"]] = record

    responses = _server_batch_reference(queries)
    diagnostic_matches = 0
    diagnostic_differences = 0
    for query, (diagnostics, goals) in zip(queries, responses, strict=True):
        reference = _record(
            query,
            contexts[query.declaration["context_id"]],
            diagnostics,
            goals,
        )
        expected = expected_by_id[reference["id"]]
        if reference["input"] != expected["input"]:
            raise ValueError(f"Reference input mismatch: {reference['id']}")
        if reference["lean_output"]["goals"] != expected["lean_output"]["goals"]:
            raise ValueError(f"Reference goal mismatch: {reference['id']}")
        reference_diagnostics = _without_truncation_linter_warnings(
            reference["lean_output"]["diagnostics"]
        )
        expected_diagnostics = _without_truncation_linter_warnings(
            expected["lean_output"]["diagnostics"]
        )
        if reference_diagnostics != expected_diagnostics:
            expected_messages = {
                diagnostic["message"] for diagnostic in expected_diagnostics
            }
            reference_messages = {
                diagnostic["message"] for diagnostic in reference_diagnostics
            }
            if not (
                expected_messages == {"unexpected end of input"}
                and reference_messages == {"expected checkColGt"}
                and expected["declaration"]["name"] == "Nonempty.eq_univ"
                and expected["cursor"]["token_text"] == "rintro"
            ):
                raise ValueError(
                    f"Unexpected reference diagnostic mismatch: {reference['id']}\n"
                    f"incremental={expected_diagnostics!r}\n"
                    f"reference={reference_diagnostics!r}"
                )
            diagnostic_differences += 1
        else:
            diagnostic_matches += 1
    if diagnostic_differences != 1:
        raise ValueError(
            f"Expected one documented reference diagnostic difference, got "
            f"{diagnostic_differences}"
        )
    return (
        len(grouped_records),
        len(queries),
        diagnostic_matches,
        diagnostic_differences,
    )

"""Build a small end-to-end Mathlib Infoview-prefix pilot."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from infoview_data.annotations import derive_annotations
from infoview_data.context import DEFAULT_CONTEXT_OUTPUT, extract_context_pilot
from infoview_data.cursorize import (
    PrefixQuery,
    TokenRange,
    _file_position,
    _normalize_diagnostic,
    _normalize_goal,
    _server_incremental_groups,
)
from infoview_data.extract import LEAN_PROJECT, PROJECT_ROOT
from infoview_data.schema import SCHEMA_VERSION, normalize_metavariable_ids
from infoview_data.training import build_training_records
from infoview_data.validation import validate_canonical_records


DEFAULT_MATHLIB_PILOT_RECORDS = (
    PROJECT_ROOT / "data" / "intermediate" / "mathlib_pilot" / "base_prefixes.jsonl"
)
DEFAULT_MATHLIB_PILOT_TRAINING = (
    PROJECT_ROOT / "data" / "processed" / "mathlib_pilot" / "training.jsonl"
)

PILOT_DECLARATIONS = (
    ("Mathlib.Data.Set.Basic", "subset_iff_notMem"),
    ("Mathlib.Data.Set.Basic", "not_subset"),
    ("Mathlib.Data.Set.Basic", "Nonempty.eq_univ"),
    ("Mathlib.Data.Set.Basic", "union_empty_iff"),
    ("Mathlib.Data.Set.Basic", "mem_dite_univ_left"),
    ("Mathlib.Logic.Basic", "eq_comm_eq"),
    ("Mathlib.Logic.Basic", "congr_heq"),
    ("Mathlib.Logic.Basic", "not_xor"),
    ("Mathlib.Logic.Basic", "forall_imp_iff_exists_imp"),
    ("Mathlib.Logic.Basic", "ite_prop_iff_or"),
)
def _stable_id(*parts: object) -> str:
    value = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _selected_declarations(
    declarations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_name: dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any]]] = {}
    for declaration in declarations:
        for proof in declaration["proofs"]:
            if proof["name"] is None:
                continue
            key = (declaration["module"], proof["name"])
            if key in by_name:
                raise ValueError(f"Duplicate Mathlib declaration: {key}")
            by_name[key] = (declaration, proof)

    selected = []
    for key in PILOT_DECLARATIONS:
        if key not in by_name:
            raise ValueError(f"Missing pilot declaration: {key}")
        declaration, proof = by_name[key]
        selected.append(
            {**declaration, "selected_name": key[1], "proof": proof}
        )
    return selected


def _record(
    query: PrefixQuery,
    context: dict[str, Any],
    raw_diagnostics: list[Any],
    raw_goals: list[Any],
) -> dict[str, Any]:
    declaration = query.declaration
    if query.cursor_kind not in {"token", "completion"}:
        raise ValueError(f"Unknown cursor kind: {query.cursor_kind}")
    if (query.cursor_kind == "token") != (query.token is not None):
        raise ValueError("Token cursors require a token; completion cursors do not")
    relative_cursor = query.cursor_byte - query.declaration_start
    prefix = query.source_bytes[
        query.declaration_start : query.cursor_byte
    ].decode()
    line, column = _file_position(query.source_bytes, query.cursor_byte)
    proof_bytes = declaration["proof_source"].encode()
    if query.token is None:
        token_text = None
        token_start_byte = None
        token_end_byte = None
    else:
        token_text = proof_bytes[
            query.token.start_byte : query.token.end_byte
        ].decode()
        token_start_byte = query.token.start_byte
        token_end_byte = query.token.end_byte
    declaration_line, declaration_column = _file_position(
        query.source_bytes, query.declaration_start
    )
    declaration_position = (declaration_line - 1, declaration_column)
    current_diagnostics = [
        item
        for item in raw_diagnostics
        if (
            item["range"]["start"]["line"],
            item["range"]["start"]["character"],
        )
        >= declaration_position
    ]
    goals = [_normalize_goal(goal) for goal in raw_goals]
    diagnostics = [_normalize_diagnostic(item) for item in current_diagnostics]
    lean_output = normalize_metavariable_ids({
        "goals": [goal.to_lean_dict() for goal in goals],
        "diagnostics": [diagnostic.to_dict() for diagnostic in diagnostics],
    })
    variant_kind = (
        "base_prefix" if query.cursor_kind == "token" else "base_completion"
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "id": _stable_id(query.declaration_id, variant_kind, relative_cursor),
        "declaration": {
            "id": query.declaration_id,
            "name": declaration["name"],
            "kind": declaration["kind"],
            "proof_kind": declaration["proof_kind"],
            "module": declaration["module"],
            "file": declaration["file"],
            "start_line": declaration["start_line"],
            "context_id": context["id"],
        },
        "variant": {
            "kind": variant_kind,
            "parent_id": query.declaration_id,
        },
        "provenance": {
            "corpus": "mathlib",
            "source_kind": "library",
            "generation_method": (
                "token_prefix"
                if query.cursor_kind == "token"
                else "declaration_completion"
            ),
            "state_source": "lean_server_at_original_file_eof",
            "context_source": "lean_source_context",
        },
        "cursor": {
            "kind": query.cursor_kind,
            "index": query.token_index,
            "file_byte_offset": query.cursor_byte,
            "declaration_byte_offset": relative_cursor,
            "declaration_character_offset": len(prefix),
            "line": line,
            "column": column,
            "token_start_byte": token_start_byte,
            "token_end_byte": token_end_byte,
            "token_text": token_text,
        },
        "input": {
            "context": context["rendered"],
            "prefix": prefix,
        },
        "lean_output": lean_output,
        "annotations": derive_annotations(lean_output),
    }


def _completion_cursor_byte(source_bytes: bytes, command_end: int) -> int:
    """Return a source-faithful cursor just outside a completed declaration."""
    if not (0 <= command_end <= len(source_bytes)):
        raise ValueError("Declaration end is outside its source file")
    cursor = command_end
    while cursor < len(source_bytes) and source_bytes[cursor] in b" \t\r\n":
        byte = source_bytes[cursor]
        cursor += 1
        if byte == 10 or (byte == 13 and source_bytes[cursor:cursor + 1] != b"\n"):
            return cursor
    if cursor > command_end:
        return cursor
    raise ValueError(
        "A declaration needs original trailing whitespace for its completion cursor"
    )


def prepare_mathlib_catalog(
    context_dir: Path,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Refresh contexts and return them with the parsed declaration catalog."""
    context_destination = context_dir.expanduser().resolve()
    extract_context_pilot(context_destination)
    subprocess.run(
        ["lake", "build", "incremental_prefix_extract"],
        cwd=LEAN_PROJECT,
        check=True,
    )
    contexts = _read_jsonl(context_destination / "contexts.jsonl")
    return (
        {context["id"]: context for context in contexts},
        _read_jsonl(context_destination / "declarations.jsonl"),
    )


def build_mathlib_prefix_records(
    declarations: list[dict[str, Any]],
    contexts_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Collect token-prefix states and one closed completion per declaration."""
    if not declarations:
        return []
    queries_by_file: dict[Path, list[PrefixQuery]] = defaultdict(list)
    prepared = []
    sources_by_path: dict[Path, bytes] = {}
    for declaration in declarations:
        path = Path(declaration["file"])
        if path not in sources_by_path:
            sources_by_path[path] = path.read_bytes()
        source_bytes = sources_by_path[path]
        command_source = source_bytes[
            declaration["start_byte"] : declaration["end_byte"]
        ].decode()
        if command_source != declaration["source"]:
            raise ValueError(
                f"Declaration source mismatch: {declaration['selected_name']}"
            )
        base_id = _stable_id(
            declaration["module"], declaration["selected_name"], command_source
        )
        prepared.append(
            (declaration, path, source_bytes, command_source, base_id)
        )
    base_id_counts = Counter(item[4] for item in prepared)

    for declaration, path, source_bytes, command_source, base_id in prepared:
        proof = declaration["proof"]
        proof_source = source_bytes[
            proof["start_byte"] : proof["end_byte"]
        ].decode()
        if proof_source != proof["source"]:
            raise ValueError(f"Proof source mismatch: {declaration['selected_name']}")
        token_ranges = [
            TokenRange(
                start_byte=token["start_byte"],
                end_byte=token["end_byte"],
            )
            for token in proof["tokens"]
        ]
        if not token_ranges:
            raise ValueError(f"Proof has no tokens: {declaration['selected_name']}")
        if token_ranges[-1].end_byte != len(proof_source.encode()):
            raise ValueError(
                f"Proof does not end at its final token: "
                f"{declaration['selected_name']}"
            )
        declaration_id = (
            base_id
            if base_id_counts[base_id] == 1
            else _stable_id(base_id, declaration["start_byte"])
        )
        start_line, _ = _file_position(source_bytes, declaration["start_byte"])
        syntax_kind = proof["declaration_kind"]
        declaration_kind = "lemma" if syntax_kind == "lemma" else "theorem"
        query_declaration = {
            "name": declaration["selected_name"],
            "kind": declaration_kind,
            "module": declaration["module"],
            "file": declaration["file"],
            "start_line": start_line,
            "proof_source": proof_source,
            "proof_kind": proof["kind"],
            "context_id": declaration["context_id"],
        }
        for token_index, token in enumerate(token_ranges):
            queries_by_file[path].append(
                PrefixQuery(
                    declaration=query_declaration,
                    source_bytes=source_bytes,
                    declaration_start=declaration["start_byte"],
                    declaration_end=declaration["end_byte"],
                    declaration_id=declaration_id,
                    token_index=token_index,
                    token=token,
                    cursor_byte=proof["start_byte"] + token.end_byte,
                )
            )
        completion_cursor = _completion_cursor_byte(
            source_bytes, declaration["end_byte"]
        )
        queries_by_file[path].append(
            PrefixQuery(
                declaration=query_declaration,
                source_bytes=source_bytes,
                declaration_start=declaration["start_byte"],
                declaration_end=completion_cursor,
                declaration_id=declaration_id,
                token_index=len(token_ranges),
                token=None,
                cursor_byte=completion_cursor,
                cursor_kind="completion",
            )
        )

    file_groups = sorted(queries_by_file.items(), key=lambda item: str(item[0]))
    groups = [
        sorted(queries, key=lambda query: query.cursor_byte)
        for _path, queries in file_groups
    ]
    paths = [path for path, _queries in file_groups]
    responses = _server_incremental_groups(groups, LEAN_PROJECT, paths)
    ordered_queries = [query for group in groups for query in group]
    return [
        _record(
            query,
            contexts_by_id[query.declaration["context_id"]],
            diagnostics,
            goals,
        )
        for query, (diagnostics, goals) in zip(
            ordered_queries, responses, strict=True
        )
    ]


def write_mathlib_dataset(
    records: list[dict[str, Any]],
    canonical_file: Path,
    training_file: Path,
) -> int:
    """Write validated canonical records and their strict training view."""
    canonical_destination = canonical_file.expanduser().resolve()
    canonical_destination.parent.mkdir(parents=True, exist_ok=True)
    with canonical_destination.open("w", encoding="utf-8") as stream:
        for record in records:
            json.dump(record, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
    return build_training_records(canonical_destination, training_file)


def validate_mathlib_pilot_records(records: list[dict[str, Any]]) -> None:
    """Check the pilot's theorem coverage and its genuine endpoint states."""
    validate_canonical_records(records)
    by_declaration: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        key = (record["declaration"]["module"], record["declaration"]["name"])
        by_declaration[key].append(record)
        if not record["input"]["context"]:
            raise ValueError(f"Missing model context for {key}")
        if record["provenance"]["state_source"] != "lean_server_at_original_file_eof":
            raise ValueError(f"Unexpected state source for {key}")

    if set(by_declaration) != set(PILOT_DECLARATIONS):
        raise ValueError("Mathlib pilot theorem coverage does not match its manifest")
    for key, group in by_declaration.items():
        group.sort(key=lambda record: record["cursor"]["index"])
        if group[0]["cursor"]["token_text"] != "by":
            raise ValueError(f"Pilot proof does not begin at `by`: {key}")
        completion = group[-1]
        if completion["cursor"].get("kind") != "completion":
            raise ValueError(f"Pilot proof has no completion cursor: {key}")
        if completion["annotations"]["goal_count"] != 0:
            raise ValueError(f"Completed source proof still has a goal: {key}")
        if completion["annotations"]["error_diagnostic_count"] != 0:
            raise ValueError(f"Completed source proof still has a Lean error: {key}")


def build_mathlib_pilot(
    canonical_file: Path = DEFAULT_MATHLIB_PILOT_RECORDS,
    training_file: Path = DEFAULT_MATHLIB_PILOT_TRAINING,
    context_dir: Path = DEFAULT_CONTEXT_OUTPUT,
) -> tuple[int, int]:
    """Create token-prefix and completion samples for ten Mathlib theorems."""
    contexts_by_id, catalog = prepare_mathlib_catalog(context_dir)
    declarations = _selected_declarations(catalog)
    records = build_mathlib_prefix_records(declarations, contexts_by_id)
    validate_mathlib_pilot_records(records)
    training_count = write_mathlib_dataset(records, canonical_file, training_file)
    return len(PILOT_DECLARATIONS), training_count

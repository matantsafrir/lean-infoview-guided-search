"""Build genuine EOF-prefix examples from completed Lean proofs."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from infoview_data.annotations import derive_annotations
from infoview_data.extract import DEFAULT_FIXTURE_OUTPUT, LEAN_PROJECT
from infoview_data.schema import (
    Diagnostic,
    Goal,
    Hypothesis,
    SCHEMA_VERSION,
    normalize_metavariable_ids,
)
from infoview_data.validation import validate_canonical_records


DEFAULT_FIXTURE_TRACES = (
    DEFAULT_FIXTURE_OUTPUT / "data" / "proof-states" / "train.jsonl"
)
DEFAULT_FIXTURE_RECORDS = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "intermediate"
    / "fixtures"
    / "base_prefixes.jsonl"
)


@dataclass(frozen=True)
class TokenRange:
    start_byte: int
    end_byte: int


@dataclass(frozen=True)
class PrefixQuery:
    declaration: dict[str, Any]
    source_bytes: bytes
    declaration_start: int
    declaration_end: int
    declaration_id: str
    token_index: int
    token: TokenRange | None
    cursor_byte: int
    cursor_kind: str = "token"


def _stable_id(*parts: object) -> str:
    joined = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(joined.encode()).hexdigest()[:20]


def _line_start_byte(source_bytes: bytes, one_indexed_line: int) -> int:
    starts = [0]
    starts.extend(index + 1 for index, byte in enumerate(source_bytes) if byte == 10)
    try:
        return starts[one_indexed_line - 1]
    except IndexError as error:
        raise ValueError(f"Line {one_indexed_line} is outside the source file") from error


def _file_position(source_bytes: bytes, byte_offset: int) -> tuple[int, int]:
    prefix = source_bytes[:byte_offset].decode()
    line = prefix.count("\n") + 1
    last_line = prefix.rsplit("\n", maxsplit=1)[-1]
    utf16_column = len(last_line.encode("utf-16-le")) // 2
    return line, utf16_column


def _decode_json_stream(stream: str) -> list[Any]:
    decoder = json.JSONDecoder()
    values = []
    position = 0
    while position < len(stream):
        while position < len(stream) and stream[position].isspace():
            position += 1
        if position == len(stream):
            break
        value, position = decoder.raw_decode(stream, position)
        values.append(value)
    return values


def _token_ranges(proof_sources: list[str]) -> list[list[TokenRange]]:
    result = subprocess.run(
        ["lake", "exe", "tokenize_proof"],
        cwd=LEAN_PROJECT,
        input=json.dumps(proof_sources, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=True,
    )
    batches = json.loads(result.stdout)
    return [
        [
            TokenRange(start_byte=token["startByte"], end_byte=token["endByte"])
            for token in batch
        ]
        for batch in batches
    ]


def _run_server_batch_reference(
    queries: list[PrefixQuery],
) -> list[tuple[list[Any], list[Any]]]:
    chunks = []
    for query in queries:
        source_prefix = query.source_bytes[: query.cursor_byte].decode()
        _, column = _file_position(query.source_bytes, query.cursor_byte)
        directive_indent = " " * column
        chunks.append(
            source_prefix
            + "\n"
            + directive_indent
            + "--⬑ collectDiagnostics\n"
            + directive_indent
            + "--⬑ goals\n"
        )
    batch_source = "\n-- RESET\n".join(chunks)

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".lean",
            prefix=".prefix_batch_",
            dir=LEAN_PROJECT,
            delete=False,
        ) as stream:
            stream.write(batch_source)
            temporary_path = Path(stream.name)
        result = subprocess.run(
            [
                str(LEAN_PROJECT / ".lake" / "build" / "bin" / "server_position_test"),
                "-p",
                str(temporary_path),
            ],
            cwd=LEAN_PROJECT,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                "Reference Lean server failed:\n"
                + (result.stderr.strip() or result.stdout.strip() or "no output")
            )
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    values = _decode_json_stream(result.stderr)
    responses: list[tuple[list[Any], list[Any]]] = []
    pending_diagnostics: list[Any] | None = None
    for value in values:
        if "diagnostics" in value:
            pending_diagnostics = value["diagnostics"]
        elif "goals" in value:
            if pending_diagnostics is None:
                raise ValueError("Lean returned goals before diagnostics")
            responses.append((pending_diagnostics, value["goals"]))
            pending_diagnostics = None
    if len(responses) != len(queries):
        raise ValueError(
            f"Expected {len(queries)} Lean responses, received {len(responses)}"
        )
    return responses


def _group_queries(queries: list[PrefixQuery]) -> list[list[PrefixQuery]]:
    groups: list[list[PrefixQuery]] = []
    for query in queries:
        if not groups or groups[-1][0].declaration_id != query.declaration_id:
            groups.append([])
        groups[-1].append(query)
    return groups


def _server_batch_reference(
    queries: list[PrefixQuery],
) -> list[tuple[list[Any], list[Any]]]:
    """Reference engine: reopen every prefix as an independent document."""
    groups = _group_queries(queries)
    with ThreadPoolExecutor(max_workers=min(4, len(groups))) as executor:
        grouped_responses = list(executor.map(_run_server_batch_reference, groups))
    return [response for group in grouped_responses for response in group]


def _server_incremental(
    queries: list[PrefixQuery],
    lean_project: Path,
) -> list[tuple[list[Any], list[Any]]]:
    """Query all prefixes through append-only edits in one Lean server session."""
    return _server_incremental_groups(_group_queries(queries), lean_project)


def _server_incremental_groups(
    groups: list[list[PrefixQuery]],
    lean_project: Path,
    document_paths: list[Path] | None = None,
) -> list[tuple[list[Any], list[Any]]]:
    """Query explicitly grouped, append-only source prefixes."""
    if document_paths is not None and len(document_paths) != len(groups):
        raise ValueError("Each incremental query group needs one document path")
    documents = []
    for document_index, group in enumerate(groups):
        if not group:
            raise ValueError("Incremental query groups cannot be empty")
        first = group[0]
        if any(query.source_bytes != first.source_bytes for query in group):
            raise ValueError("An incremental group must use one source file")
        if any(
            left.cursor_byte >= right.cursor_byte
            for left, right in zip(group, group[1:])
        ):
            raise ValueError("Incremental cursor positions must strictly increase")
        previous_cursor = first.cursor_byte
        first_line, first_column = _file_position(
            first.source_bytes, first.cursor_byte
        )
        steps = [
            {
                "append": "",
                "position": {"line": first_line - 1, "character": first_column},
            }
        ]
        for query in group[1:]:
            appended = query.source_bytes[previous_cursor : query.cursor_byte].decode()
            line, column = _file_position(query.source_bytes, query.cursor_byte)
            steps.append(
                {
                    "append": appended,
                    "position": {"line": line - 1, "character": column},
                }
            )
            previous_cursor = query.cursor_byte
        documents.append(
            {
                "path": str(
                    document_paths[document_index]
                    if document_paths is not None
                    else lean_project
                    / f".incremental_prefix_{document_index}.lean"
                ),
                "initialText": first.source_bytes[: first.cursor_byte].decode(),
                "steps": steps,
            }
        )

    result = subprocess.run(
        ["lake", "exe", "incremental_prefix_extract"],
        cwd=lean_project,
        input=json.dumps(documents, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "Incremental Lean server failed:\n"
            + (result.stderr.strip() or result.stdout.strip() or "no output")
        )
    outputs = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    expected_count = sum(len(group) for group in groups)
    if len(outputs) != expected_count:
        raise ValueError(
            f"Expected {expected_count} incremental responses, received {len(outputs)}"
        )
    responses = []
    output_index = 0
    for document_index, group in enumerate(groups):
        for step_index, _query in enumerate(group):
            output = outputs[output_index]
            if (
                output["document"] != document_index
                or output["step"] != step_index
            ):
                raise ValueError("Incremental Lean responses arrived out of order")
            responses.append((output["diagnostics"], output["goals"]))
            output_index += 1
    return responses


def _tagged_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_tagged_text(item) for item in value)
    if isinstance(value, dict):
        if "text" in value:
            return value["text"]
        if "append" in value:
            return "".join(_tagged_text(item) for item in value["append"])
        if "tag" in value:
            return _tagged_text(value["tag"][1])
    raise ValueError(f"Unknown tagged-text value: {value!r}")


def _normalize_goal(raw: dict[str, Any]) -> Goal:
    hypotheses = []
    pretty_lines = []
    user_name = raw.get("userName")
    if user_name:
        pretty_lines.append(f"case {user_name}")
    for hypothesis in raw["hyps"]:
        hypothesis_type = _tagged_text(hypothesis["type"])
        value_raw = hypothesis.get("val")
        value = _tagged_text(value_raw) if value_raw is not None else None
        names = tuple(hypothesis["names"])
        hypotheses.append(
            Hypothesis(
                names=names,
                type=hypothesis_type,
                is_let=value is not None,
                value=value,
            )
        )
        joined_names = " ".join(names)
        if value is None:
            pretty_lines.append(f"{joined_names} : {hypothesis_type}")
        else:
            pretty_lines.append(f"{joined_names} : {hypothesis_type} := {value}")
    target = _tagged_text(raw["type"])
    goal_prefix = raw.get("goalPrefix", "⊢ ")
    pretty_lines.append(f"{goal_prefix}{target}")
    return Goal(
        hypotheses=tuple(hypotheses),
        target=target,
        pretty="\n".join(pretty_lines),
        user_name=user_name,
        goal_prefix=goal_prefix,
    )


def _normalize_diagnostic(raw: dict[str, Any]) -> Diagnostic:
    severities = {1: "error", 2: "warning", 3: "information", 4: "hint"}
    return Diagnostic(
        severity=severities.get(raw.get("severity"), "unknown"),
        message=raw["message"],
    )


def _record(
    query: PrefixQuery,
    raw_diagnostics: list[Any],
    raw_goals: list[Any],
) -> dict[str, Any]:
    if query.cursor_kind != "token" or query.token is None:
        raise ValueError("Fixture records require a genuine token cursor")
    declaration = query.declaration
    declaration_bytes = query.source_bytes[
        query.declaration_start : query.declaration_end
    ]
    relative_cursor = query.cursor_byte - query.declaration_start
    prefix_bytes = declaration_bytes[:relative_cursor]
    prefix = prefix_bytes.decode()
    line, column = _file_position(query.source_bytes, query.cursor_byte)
    proof_bytes = declaration["proof_source"].encode()
    token_text = proof_bytes[query.token.start_byte : query.token.end_byte].decode()
    goals = [_normalize_goal(goal) for goal in raw_goals]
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
    diagnostics = [_normalize_diagnostic(item) for item in current_diagnostics]
    lean_output = normalize_metavariable_ids({
        "goals": [goal.to_lean_dict() for goal in goals],
        "diagnostics": [diagnostic.to_dict() for diagnostic in diagnostics],
    })

    return {
        "schema_version": SCHEMA_VERSION,
        "id": _stable_id(query.declaration_id, "base_prefix", relative_cursor),
        "declaration": {
            "id": query.declaration_id,
            "name": declaration["name"],
            "kind": declaration["decl_kind"],
            "module": declaration["module"],
            "file": declaration["file"],
            "start_line": declaration["start_line"],
        },
        "variant": {
            "kind": "base_prefix",
            "parent_id": query.declaration_id,
        },
        "provenance": {
            "corpus": "fixtures",
            "source_kind": "handwritten",
            "generation_method": "token_prefix",
            "state_source": "lean_server_at_eof",
        },
        "cursor": {
            "kind": "token",
            "index": query.token_index,
            "file_byte_offset": query.cursor_byte,
            "declaration_byte_offset": relative_cursor,
            "declaration_character_offset": len(prefix),
            "line": line,
            "column": column,
            "token_start_byte": query.token.start_byte,
            "token_end_byte": query.token.end_byte,
            "token_text": token_text,
        },
        "input": {"prefix": prefix},
        "lean_output": lean_output,
        "annotations": derive_annotations(lean_output),
    }


def build_base_prefix_records(
    trace_file: Path = DEFAULT_FIXTURE_TRACES,
    output_file: Path = DEFAULT_FIXTURE_RECORDS,
    lean_project: Path = LEAN_PROJECT,
    engine: str = "incremental",
) -> int:
    """Create one genuine EOF example after every token in each fixture proof."""
    subprocess.run(
        [
            "lake",
            "build",
            "tokenize_proof",
            "server_position_test",
            "incremental_prefix_extract",
        ],
        cwd=lean_project,
        check=True,
    )
    declarations = []
    with trace_file.expanduser().resolve().open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                declaration = json.loads(line)
                if declaration["outcome"] == "ok":
                    declarations.append(declaration)
    declarations.sort(key=lambda item: (item["file"], item["start_line"], item["name"]))

    ranges_by_declaration = _token_ranges(
        [declaration["proof_source"] for declaration in declarations]
    )
    queries = []
    for declaration, token_ranges in zip(
        declarations, ranges_by_declaration, strict=True
    ):
        source_bytes = (lean_project / declaration["file"]).read_bytes()
        proof_start = declaration["proof_start_byte"]
        proof_end = declaration["proof_end_byte"]
        if source_bytes[proof_start:proof_end].decode() != declaration["proof_source"]:
            raise ValueError(f"Proof source mismatch: {declaration['name']}")
        declaration_start = _line_start_byte(source_bytes, declaration["start_line"])
        declaration_end = proof_end
        declaration_text = source_bytes[declaration_start:declaration_end].decode()
        declaration_id = _stable_id(
            declaration["module"], declaration["name"], declaration_text
        )
        for token_index, token in enumerate(token_ranges):
            queries.append(
                PrefixQuery(
                    declaration=declaration,
                    source_bytes=source_bytes,
                    declaration_start=declaration_start,
                    declaration_end=declaration_end,
                    declaration_id=declaration_id,
                    token_index=token_index,
                    token=token,
                    cursor_byte=proof_start + token.end_byte,
                )
            )

    if engine == "incremental":
        responses = _server_incremental(queries, lean_project)
    elif engine == "reference":
        responses = _server_batch_reference(queries)
    else:
        raise ValueError(f"Unknown prefix extraction engine: {engine}")
    records = [
        _record(query, raw_diagnostics, raw_goals)
        for query, (raw_diagnostics, raw_goals) in zip(
            queries, responses, strict=True
        )
    ]
    validate_canonical_records(records)
    destination = output_file.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as stream:
        for record in records:
            json.dump(record, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
    return len(records)

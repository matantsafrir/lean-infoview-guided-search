"""Extract shared, source-faithful Lean context for declarations."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from infoview_data.extract import LEAN_PROJECT, PROJECT_ROOT


MATHLIB_ROOT = LEAN_PROJECT / ".lake" / "packages" / "mathlib"
DEFAULT_CONTEXT_OUTPUT = PROJECT_ROOT / "data" / "intermediate" / "context_pilot"
PILOT_FILES = (
    (MATHLIB_ROOT / "Mathlib" / "Data" / "Set" / "Basic.lean", "Mathlib.Data.Set.Basic"),
    (MATHLIB_ROOT / "Mathlib" / "Logic" / "Basic.lean", "Mathlib.Logic.Basic"),
)

SCOPE_OPEN_KINDS = {
    "Lean.Parser.Command.namespace",
    "Lean.Parser.Command.section",
}
SCOPE_CLOSE_KIND = "Lean.Parser.Command.end"
CONTEXT_KINDS = {
    "Lean.Parser.Command.variable",
    "Lean.Parser.Command.open",
    "Lean.Parser.Command.universe",
    "Lean.Parser.Command.export",
    "Lean.Parser.Command.attribute",
    "Lean.Parser.Command.elab",
    "Lean.Parser.Command.in",
    "Lean.Parser.Command.initialize_simps_projections",
    "Lean.Parser.Command.macro",
    "Lean.Parser.Command.mixfix",
    "Lean.Parser.Command.notation",
    "Lean.Parser.Command.syntax",
    "Aesop.Frontend.Parser.declareRuleSets",
    "Mathlib.Notation3.notation3",
    "Mathlib.Tactic.scopedNS",
    "Mathlib.Tactic.ToDual.«commandTo_dual_insert_cast_:=_»",
    "Mathlib.Tactic.ToDual.«commandTo_dual_name_hint__,,»",
}
IGNORED_KINDS = {
    "Lean.Parser.Command.declaration",
    "lemma",
    "Lean.Parser.Command.moduleDoc",
    "Lean.Parser.Command.eoi",
    "Lean.Parser.Command.assertNotExists",
    "Lean.Parser.Command.grindPattern",
    "Lean.Parser.«command_Simproc_decl_(_):=_»",
    "Batteries.Tactic.Alias.alias",
    "Batteries.Tactic.Alias.aliasLR",
    "Batteries.Util.LibraryNote.commandLibrary_note___",
    "Lean.Parser.Command.addDocString",
    "Lean.Parser.Command.assertNotImported",
    "Lean.Parser.Command.deprecated_module",
    "adaptationNoteCmd",
}
CONTEXT_PREFIXES = (
    "include ",
    "omit ",
    "local notation ",
    "notation ",
    "scoped notation ",
    "local syntax ",
    "syntax ",
    "macro ",
    "macro_rules",
    "local instance ",
    "local attribute ",
    "attribute [local",
    "set_option ",
)
DECLARATION_PREFIX = re.compile(
    r"^(?:@\[[^\]]*\]\s*)*(?:protected\s+|private\s+|noncomputable\s+|"
    r"unsafe\s+|public\s+)*(?:theorem|lemma|def|abbrev|opaque|instance|class|"
    r"structure|inductive|coinductive)\b"
)


def _stable_id(*parts: object) -> str:
    value = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def _normalize_header(header: str) -> str:
    """Drop leading file commentary while preserving module/import source text."""
    lines = header.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if (
            stripped in {"module", "prelude"}
            or stripped.startswith("import ")
            or stripped.startswith("public import ")
            or stripped.startswith("meta import ")
        ):
            return "\n".join(lines[index:]).strip() + "\n"
    return ""


def _is_context_command(command: dict[str, Any]) -> bool:
    if (
        command["kind"] == "Lean.Parser.Command.in"
        and command["declarations"]
    ):
        return False
    if command["kind"] in CONTEXT_KINDS:
        return True
    source = command["source"].lstrip()
    if source.startswith("set_option ") and command["declarations"]:
        return False
    return source.startswith(CONTEXT_PREFIXES)


def _is_declaration(command: dict[str, Any]) -> bool:
    if command["declarations"]:
        return True
    if command["kind"] in {"Lean.Parser.Command.declaration", "lemma"}:
        return True
    return DECLARATION_PREFIX.match(command["source"].lstrip()) is not None


def _render_context(header: str, commands: list[dict[str, Any]]) -> str:
    pieces = [header.rstrip()]
    pieces.extend(command["source"].strip() for command in commands)
    return "\n\n".join(piece for piece in pieces if piece) + "\n\n"


def validate_context_catalog(
    contexts: list[dict[str, Any]], declarations: list[dict[str, Any]]
) -> None:
    """Reject dangling references, duplicate spans, and altered renderings."""
    contexts_by_id = {context["id"]: context for context in contexts}
    if len(contexts_by_id) != len(contexts):
        raise ValueError("Duplicate context IDs")

    referenced_contexts = {item["context_id"] for item in declarations}
    missing_contexts = referenced_contexts - contexts_by_id.keys()
    if missing_contexts:
        raise ValueError(f"Unknown context IDs: {sorted(missing_contexts)}")

    unused_contexts = contexts_by_id.keys() - referenced_contexts
    if unused_contexts:
        raise ValueError(f"Unreferenced context IDs: {sorted(unused_contexts)}")

    declaration_spans = {
        (item["file"], item["start_byte"], item["end_byte"])
        for item in declarations
    }
    if len(declaration_spans) != len(declarations):
        raise ValueError("Duplicate declaration spans")

    for context in contexts:
        if context["source"] != "lean_source_context":
            raise ValueError(f"Unexpected context source for {context['id']}")
        expected = _render_context(
            context["header"],
            [{"source": command["source"]} for command in context["commands"]],
        )
        if context["rendered"] != expected:
            raise ValueError(f"Altered rendered context for {context['id']}")

    for declaration in declarations:
        for proof in declaration["proofs"]:
            if proof["kind"] not in {"simple", "equations", "where_body"}:
                raise ValueError(f"Unknown proof kind: {proof['kind']!r}")
            proof_size = len(proof["source"].encode())
            if proof["end_byte"] - proof["start_byte"] != proof_size:
                raise ValueError("Proof source length does not match its byte range")
            if not proof["tokens"]:
                raise ValueError("A declaration proof has no Lean tokens")
            previous_end = -1
            for token in proof["tokens"]:
                start = token["start_byte"]
                end = token["end_byte"]
                if not (0 <= start < end <= proof_size):
                    raise ValueError("Proof token is outside its source range")
                if start < previous_end:
                    raise ValueError("Proof tokens overlap or are out of order")
                previous_end = end


def build_context_catalog(
    files: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build deduplicated contexts and declaration-to-context references."""
    contexts_by_id: dict[str, dict[str, Any]] = {}
    declarations = []

    for file_record in files:
        if file_record["hasErrors"]:
            details = "\n".join(file_record.get("errors", [])) or "no details"
            raise ValueError(
                f"Lean reported errors in {file_record['module']}:\n{details}"
            )
        global_commands: list[dict[str, Any]] = []
        scopes: list[dict[str, Any]] = []
        header = _normalize_header(file_record["headerSource"])

        for command in file_record["commands"]:
            kind = command["kind"]
            if kind in SCOPE_OPEN_KINDS:
                scopes.append({"opening": command, "commands": []})
                continue
            if kind == SCOPE_CLOSE_KIND:
                if not scopes:
                    raise ValueError(
                        f"Unmatched end command in {file_record['module']}"
                    )
                scopes.pop()
                continue
            if _is_context_command(command):
                target = scopes[-1]["commands"] if scopes else global_commands
                target.append(command)
                continue
            if _is_declaration(command):
                active_commands = list(global_commands)
                for scope in scopes:
                    active_commands.append(scope["opening"])
                    active_commands.extend(scope["commands"])
                context_id = _stable_id(
                    file_record["module"],
                    header,
                    *(item["source"] for item in active_commands),
                )
                if context_id not in contexts_by_id:
                    contexts_by_id[context_id] = {
                        "id": context_id,
                        "source": "lean_source_context",
                        "module": file_record["module"],
                        "header": header,
                        "commands": [
                            {
                                "kind": item["kind"],
                                "source": item["source"],
                                "start_byte": item["startByte"],
                                "end_byte": item["endByte"],
                            }
                            for item in active_commands
                        ],
                        "rendered": _render_context(
                            header, active_commands
                        ),
                    }
                declarations.append(
                    {
                        "module": file_record["module"],
                        "file": file_record["path"],
                        "kind": kind,
                        "names": [
                            declaration["name"]
                            for declaration in command["declarations"]
                            if declaration["name"] is not None
                        ],
                        "proofs": [
                            {
                                "name": declaration["name"],
                                "declaration_kind": declaration["kind"],
                                "declaration_start_byte": declaration["startByte"],
                                "declaration_end_byte": declaration["endByte"],
                                "kind": declaration["proofKind"],
                                "start_byte": declaration["proofStartByte"],
                                "end_byte": declaration["proofEndByte"],
                                "source": declaration["proofSource"],
                                "tokens": [
                                    {
                                        "start_byte": token["startByte"]
                                        - declaration["proofStartByte"],
                                        "end_byte": token["endByte"]
                                        - declaration["proofStartByte"],
                                    }
                                    for token in declaration["proofTokens"]
                                ],
                            }
                            for declaration in command["declarations"]
                            if declaration["proofStartByte"] is not None
                        ],
                        "start_byte": command["startByte"],
                        "end_byte": command["endByte"],
                        "source": command["source"],
                        "context_id": context_id,
                    }
                )
                continue
            if kind not in IGNORED_KINDS:
                excerpt = command["source"].replace("\n", " ")[:160]
                raise ValueError(
                    f"Unsupported command kind {kind!r} in "
                    f"{file_record['module']}: {excerpt}"
                )

    contexts = sorted(contexts_by_id.values(), key=lambda item: item["id"])
    validate_context_catalog(contexts, declarations)
    return contexts, declarations


def extract_context_commands(
    files: tuple[tuple[Path, str], ...],
    *,
    build: bool = True,
) -> list[dict[str, Any]]:
    """Ask Lean for parsed commands in an explicit list of source modules."""
    if build:
        subprocess.run(
            ["lake", "build", "extract_context_commands"],
            cwd=LEAN_PROJECT,
            check=True,
        )
    payload = [
        {"path": str(path.resolve()), "module": module} for path, module in files
    ]
    result = subprocess.run(
        ["lake", "exe", "extract_context_commands"],
        cwd=LEAN_PROJECT,
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=True,
    )
    return [json.loads(line) for line in result.stdout.splitlines() if line.strip()]


def extract_context_pilot(output_dir: Path = DEFAULT_CONTEXT_OUTPUT) -> tuple[int, int]:
    """Extract shared contexts for representative logic and set modules."""
    file_records = extract_context_commands(PILOT_FILES)
    contexts, declarations = build_context_catalog(file_records)
    destination = output_dir.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    for name, records in (
        ("contexts.jsonl", contexts),
        ("declarations.jsonl", declarations),
    ):
        with (destination / name).open("w", encoding="utf-8") as stream:
            for record in records:
                json.dump(record, stream, ensure_ascii=False, sort_keys=True)
                stream.write("\n")
    return len(contexts), len(declarations)

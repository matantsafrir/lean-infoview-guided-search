"""Focused tests for Mathlib pilot record construction."""

from collections import Counter

import infoview_data.mathlib_pilot as mathlib_pilot
from infoview_data.cursorize import PrefixQuery, TokenRange
from infoview_data.mathlib_pilot import _record, build_mathlib_prefix_records
from infoview_data.validation import validate_canonical_records


def test_mathlib_record_keeps_context_separate_from_declaration_prefix() -> None:
    source = "theorem demo : True := by"
    source_bytes = source.encode()
    proof_start = source.index("by")
    query = PrefixQuery(
        declaration={
            "name": "demo",
            "kind": "theorem",
            "module": "Demo",
            "file": "/Demo.lean",
            "start_line": 1,
            "proof_source": "by",
            "proof_kind": "simple",
            "context_id": "context-1",
        },
        source_bytes=source_bytes,
        declaration_start=0,
        declaration_end=len(source_bytes),
        declaration_id="declaration-1",
        token_index=0,
        token=TokenRange(start_byte=0, end_byte=2),
        cursor_byte=proof_start + 2,
    )

    record = _record(
        query,
        {"id": "context-1", "rendered": "import Mathlib\n\n"},
        [],
        [],
    )

    assert record["input"] == {
        "context": "import Mathlib\n\n",
        "prefix": source,
    }
    assert record["declaration"]["context_id"] == "context-1"


def _token_spans(source: str, token_texts: list[str]) -> list[dict[str, int]]:
    spans = []
    search_start = 0
    source_bytes = source.encode()
    for text in token_texts:
        token_bytes = text.encode()
        start = source_bytes.index(token_bytes, search_start)
        end = start + len(token_bytes)
        spans.append({"start_byte": start, "end_byte": end})
        search_start = end
    return spans


def test_prefix_builder_uses_catalog_tokens_for_every_proof_form(
    tmp_path, monkeypatch
) -> None:
    examples = [
        ("tacticProof", "by trivial", "simple", ["by", "trivial"]),
        ("directProof", "True.intro", "simple", ["True.intro"]),
        ("equationProof", "| _ => rfl", "equations", ["|", "_", "=>", "rfl"]),
        (
            "whereProof",
            "where\n  left := True.intro\n  right := True.intro",
            "where_body",
            ["where", "left", ":=", "True.intro", "right", ":=", "True.intro"],
        ),
    ]
    commands = [
        f"theorem {name} : True := {proof}"
        if proof_kind == "simple"
        else f"theorem {name} : True {proof}"
        for name, proof, proof_kind, _tokens in examples
    ]
    source = "\n\n".join(commands) + "\n"
    source_file = tmp_path / "ProofForms.lean"
    source_file.write_text(source)

    declarations = []
    command_search_start = 0
    for (name, proof, proof_kind, token_texts), command in zip(
        examples, commands, strict=True
    ):
        command_start = source.index(command, command_search_start)
        command_end = command_start + len(command)
        proof_start = source.index(proof, command_start)
        declarations.append(
            {
                "module": "ProofForms",
                "file": str(source_file),
                "start_byte": command_start,
                "end_byte": command_end,
                "source": command,
                "context_id": "context-1",
                "selected_name": name,
                "proof": {
                    "name": name,
                    "declaration_kind": "Lean.Parser.Command.theorem",
                    "start_byte": proof_start,
                    "end_byte": proof_start + len(proof.encode()),
                    "source": proof,
                    "kind": proof_kind,
                    "tokens": _token_spans(proof, token_texts),
                },
            }
        )
        command_search_start = command_end

    def fake_server(groups, _lean_project, paths):
        assert paths == [source_file]
        return [([], []) for group in groups for _query in group]

    monkeypatch.setattr(
        mathlib_pilot, "_server_incremental_groups", fake_server
    )
    records = build_mathlib_prefix_records(
        declarations,
        {"context-1": {"id": "context-1", "rendered": "import Mathlib\n\n"}},
    )

    validate_canonical_records(records)
    assert len(records) == 18
    assert Counter(record["variant"]["kind"] for record in records) == {
        "base_prefix": 14,
        "base_completion": 4,
    }
    completion_records = [
        record
        for record in records
        if record["cursor"]["kind"] == "completion"
    ]
    assert len(completion_records) == 4
    assert all(record["cursor"]["token_text"] is None for record in completion_records)
    assert all(record["input"]["prefix"].endswith("\n") for record in completion_records)
    assert all(record["lean_output"]["goals"] == [] for record in completion_records)
    assert {record["declaration"]["name"] for record in records} == {
        "tacticProof",
        "directProof",
        "equationProof",
        "whereProof",
    }


def test_duplicate_declaration_text_gets_position_salted_ids(
    tmp_path, monkeypatch
) -> None:
    command = "theorem repeated : True := by trivial"
    source = f"{command}\n\n{command}\n"
    source_file = tmp_path / "Repeated.lean"
    source_file.write_text(source)
    declarations = []
    search_start = 0
    for _index in range(2):
        command_start = source.index(command, search_start)
        command_end = command_start + len(command)
        proof = "by trivial"
        proof_start = source.index(proof, command_start)
        declarations.append(
            {
                "module": "Repeated",
                "file": str(source_file),
                "start_byte": command_start,
                "end_byte": command_end,
                "source": command,
                "context_id": "context-1",
                "selected_name": "repeated",
                "proof": {
                    "name": "repeated",
                    "declaration_kind": "Lean.Parser.Command.theorem",
                    "start_byte": proof_start,
                    "end_byte": proof_start + len(proof),
                    "source": proof,
                    "kind": "simple",
                    "tokens": _token_spans(proof, ["by", "trivial"]),
                },
            }
        )
        search_start = command_end

    monkeypatch.setattr(
        mathlib_pilot,
        "_server_incremental_groups",
        lambda groups, _lean_project, _paths: [
            ([], []) for group in groups for _query in group
        ],
    )
    records = build_mathlib_prefix_records(
        declarations,
        {"context-1": {"id": "context-1", "rendered": "import Mathlib\n\n"}},
    )

    validate_canonical_records(records)
    assert len({record["declaration"]["id"] for record in records}) == 2
    assert len({record["id"] for record in records}) == 6

"""Tests for automatic Stage 2 declaration selection and validation."""

from infoview_data.mathlib_stage2 import select_stage2_declarations


def _catalog_row(
    kind: str,
    proof: str,
    name: str | None = "demo",
    proof_kind: str = "simple",
) -> dict:
    return {
        "module": "Demo",
        "file": "/Demo.lean",
        "start_byte": 0,
        "end_byte": 10,
        "source": "declaration",
        "context_id": "context",
        "names": [] if name is None else [name],
        "proofs": [
            {
                "name": name,
                "declaration_kind": kind,
                "declaration_start_byte": 0,
                "declaration_end_byte": 10,
                "start_byte": 5,
                "end_byte": 10,
                "source": proof,
                "kind": proof_kind,
                "tokens": [{"start_byte": 0, "end_byte": len(proof.encode())}],
            }
        ],
    }


def test_stage2_selects_all_named_theorem_and_lemma_proof_forms() -> None:
    catalog = [
        _catalog_row("Lean.Parser.Command.theorem", "by trivial", "theoremDemo"),
        _catalog_row("lemma", "by\n  trivial", "lemmaDemo"),
        _catalog_row("Lean.Parser.Command.definition", "by exact 1", "defDemo"),
        _catalog_row("Lean.Parser.Command.theorem", "by_contra", "termDemo"),
        _catalog_row("Lean.Parser.Command.theorem", "rfl", "rflDemo"),
        _catalog_row(
            "Lean.Parser.Command.theorem",
            "| 0 => rfl",
            "equationDemo",
            "equations",
        ),
        _catalog_row(
            "Lean.Parser.Command.theorem",
            "where field := rfl",
            "whereDemo",
            "where_body",
        ),
        _catalog_row("Lean.Parser.Command.theorem", "by trivial", None),
    ]

    selected, outcomes = select_stage2_declarations(catalog)

    assert [item["selected_name"] for item in selected] == [
        "theoremDemo",
        "lemmaDemo",
        "termDemo",
        "rflDemo",
        "equationDemo",
        "whereDemo",
    ]
    assert outcomes == {
        "not_theorem_or_lemma": 1,
        "selected": 6,
        "unnamed": 1,
    }


def test_stage2_selection_rejects_unaccounted_catalog_shapes() -> None:
    row = _catalog_row("Lean.Parser.Command.theorem", "by trivial")
    row["proofs"] = row["proofs"] * 2
    selected, outcomes = select_stage2_declarations([row])
    assert selected == []
    assert outcomes == {"multiple_declarations_in_command": 1}

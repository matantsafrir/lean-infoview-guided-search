"""Tests for source-faithful scoped context extraction."""

import copy

import pytest

from infoview_data.context import build_context_catalog, validate_context_catalog


def _command(kind: str, source: str, start: int, declarations=None) -> dict:
    declarations = declarations or []
    for declaration in declarations:
        declaration.setdefault("kind", "Lean.Parser.Command.theorem")
        declaration.setdefault("proofStartByte", None)
        declaration.setdefault("proofEndByte", None)
        declaration.setdefault("proofSource", None)
        declaration.setdefault("proofKind", None)
        declaration.setdefault("proofTokens", [])
    return {
        "kind": kind,
        "source": source,
        "startByte": start,
        "endByte": start + len(source.encode()),
        "declarations": declarations,
    }


def test_nested_context_is_added_and_removed_by_scope() -> None:
    declaration = [{"name": "demo", "startByte": 0, "endByte": 1}]
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "import Mathlib\n",
        "hasErrors": False,
        "commands": [
            _command("Lean.Parser.Command.open", "open Function", 1),
            _command("Lean.Parser.Command.namespace", "namespace Demo", 2),
            _command(
                "Lean.Parser.Command.variable", "variable {α : Type*}", 3
            ),
            _command("Lean.Parser.Command.declaration", "theorem a := by", 4, declaration),
            _command("Lean.Parser.Command.section", "section Inner", 5),
            _command("custom", 'local notation "X" => α', 6),
            _command("Lean.Parser.Command.declaration", "theorem b := by", 7, declaration),
            _command("Lean.Parser.Command.end", "end Inner", 8),
            _command("Lean.Parser.Command.declaration", "theorem c := by", 9, declaration),
            _command("Lean.Parser.Command.end", "end Demo", 10),
        ],
    }

    contexts, declarations = build_context_catalog([file_record])
    rendered_by_theorem = {
        declaration["source"]: next(
            context["rendered"]
            for context in contexts
            if context["id"] == declaration["context_id"]
        )
        for declaration in declarations
    }

    assert "open Function" in rendered_by_theorem["theorem a := by"]
    assert "namespace Demo" in rendered_by_theorem["theorem a := by"]
    assert "variable {α : Type*}" in rendered_by_theorem["theorem a := by"]
    assert "section Inner" in rendered_by_theorem["theorem b := by"]
    assert "local notation" in rendered_by_theorem["theorem b := by"]
    assert "section Inner" not in rendered_by_theorem["theorem c := by"]
    assert "local notation" not in rendered_by_theorem["theorem c := by"]


def test_header_comments_are_not_model_context() -> None:
    declaration = [{"name": "demo", "startByte": 0, "endByte": 1}]
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "/- copyright -/\nmodule\n\npublic import Mathlib.Logic.Basic\n",
        "hasErrors": False,
        "commands": [
            _command(
                "Lean.Parser.Command.declaration",
                "theorem demo := by",
                1,
                declaration,
            )
        ],
    }
    contexts, _ = build_context_catalog([file_record])
    assert "copyright" not in contexts[0]["rendered"]
    assert contexts[0]["rendered"].startswith("module\n")
    assert "public import Mathlib.Logic.Basic" in contexts[0]["rendered"]


def test_unknown_command_kind_fails_explicitly() -> None:
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "",
        "hasErrors": False,
        "commands": [_command("unknown.command", "mystery command", 0)],
    }
    with pytest.raises(ValueError, match="Unsupported command kind"):
        build_context_catalog([file_record])


def test_mathlib_syntax_and_attribute_commands_are_preserved_as_context() -> None:
    declaration = [{"name": "demo", "startByte": 0, "endByte": 1}]
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "import Mathlib\n",
        "hasErrors": False,
        "commands": [
            _command(
                "Lean.Parser.Command.notation",
                'notation "X" => Nat',
                1,
            ),
            _command(
                "Lean.Parser.Command.attribute",
                "attribute [simp] Nat.add_zero",
                2,
            ),
            _command(
                "Lean.Parser.Command.declaration",
                "theorem demo := by trivial",
                3,
                declaration,
            ),
        ],
    }

    contexts, declarations = build_context_catalog([file_record])

    assert len(declarations) == 1
    assert 'notation "X"' in contexts[0]["rendered"]
    assert "attribute [simp]" in contexts[0]["rendered"]


def test_wrapped_declaration_is_not_misclassified_as_context() -> None:
    declaration = [{"name": "demo", "startByte": 0, "endByte": 1}]
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "import Mathlib\n",
        "hasErrors": False,
        "commands": [
            _command(
                "Lean.Parser.Command.in",
                "open Nat in theorem demo : True := by trivial",
                1,
                declaration,
            )
        ],
    }

    _contexts, declarations = build_context_catalog([file_record])

    assert len(declarations) == 1
    assert declarations[0]["source"].startswith("open Nat in theorem")


def test_documentation_only_commands_are_ignored() -> None:
    declaration = [{"name": "demo", "startByte": 0, "endByte": 1}]
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "import Mathlib\n",
        "hasErrors": False,
        "commands": [
            _command(
                "Lean.Parser.Command.deprecated_module",
                'deprecated_module (since := "2026-01-01")',
                1,
            ),
            _command(
                "Lean.Parser.Command.declaration",
                "theorem demo := by trivial",
                2,
                declaration,
            ),
        ],
    }

    contexts, _declarations = build_context_catalog([file_record])

    assert "deprecated_module" not in contexts[0]["rendered"]


def test_local_instance_is_context_but_wrapped_option_is_declaration() -> None:
    local_instance = [{"name": "localDemo", "startByte": 0, "endByte": 1}]
    wrapped_theorem = [{"name": "demo", "startByte": 0, "endByte": 1}]
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "import Mathlib\n",
        "hasErrors": False,
        "commands": [
            _command(
                "Lean.Parser.Command.declaration",
                "local instance localDemo : Inhabited Nat := ⟨0⟩",
                1,
                local_instance,
            ),
            _command(
                "Lean.Parser.Command.setOption",
                "set_option autoImplicit false in theorem demo : True := by trivial",
                2,
                wrapped_theorem,
            ),
        ],
    }

    contexts, declarations = build_context_catalog([file_record])

    assert len(declarations) == 1
    assert declarations[0]["source"].startswith("set_option autoImplicit")
    assert "local instance localDemo" in contexts[0]["rendered"]
    assert "set_option autoImplicit" not in contexts[0]["rendered"]


def test_catalog_validation_rejects_altered_rendering() -> None:
    declaration = [{"name": "demo", "startByte": 0, "endByte": 1}]
    file_record = {
        "module": "Demo",
        "path": "/Demo.lean",
        "headerSource": "import Mathlib\n",
        "hasErrors": False,
        "commands": [
            _command(
                "Lean.Parser.Command.declaration",
                "theorem demo : True := by trivial",
                1,
                declaration,
            )
        ],
    }
    contexts, declarations = build_context_catalog([file_record])
    altered_contexts = copy.deepcopy(contexts)
    altered_contexts[0]["rendered"] += "made up input"

    with pytest.raises(ValueError, match="Altered rendered context"):
        validate_context_catalog(altered_contexts, declarations)

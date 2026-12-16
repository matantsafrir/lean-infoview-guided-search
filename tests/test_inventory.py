"""Tests for full-corpus inventory selection and reporting."""

import json
from pathlib import Path
from types import SimpleNamespace

import infoview_data.inventory as inventory_module
from infoview_data.inventory import (
    _scan_candidates,
    build_inventory_data,
    render_inventory_report,
)


def _declaration(kind: str, proof: str | None, tokens: int | None) -> dict:
    return {
        "name": "demo",
        "kind": kind,
        "startByte": 0,
        "endByte": 10,
        "proofStartByte": 5 if proof is not None else None,
        "proofEndByte": 10 if proof is not None else None,
        "proofSource": proof,
        "tokenCount": tokens,
    }


def test_inventory_counts_all_named_theorem_and_lemma_proofs(tmp_path) -> None:
    source = tmp_path / "Demo.lean"
    source.write_text("theorem demo : True := by trivial")
    records = [
        {
            "path": str(source),
            "module": "Mathlib.Logic.Demo",
            "hasErrors": False,
            "errors": [],
            "declarations": [
                _declaration("Lean.Parser.Command.theorem", "by trivial", 2),
                _declaration("Lean.Parser.Command.theorem", "rfl", 1),
                _declaration("Lean.Parser.Command.definition", "by exact 1", 3),
            ],
        }
    ]

    inventory = build_inventory_data(
        records, {"Mathlib.Logic.Demo": "logic"}
    )

    assert inventory["totals"]["eligible_declarations"] == 2
    assert inventory["totals"]["expected_token_prefix_records"] == 3
    assert inventory["totals"]["expected_completion_records"] == 2
    assert inventory["totals"]["expected_prefix_records"] == 5
    assert inventory["totals"]["selection"] == {
        "not_theorem_or_lemma": 1,
        "selected": 2,
    }
    report = render_inventory_report(inventory)
    assert "`Mathlib.Logic.Demo`" in report
    assert "Expected token-prefix records: **3**" in report
    assert "Expected completion records: **2**" in report
    assert "Expected total records: **5**" in report


def test_inventory_retry_matches_the_returned_module_not_output_position(
    monkeypatch,
) -> None:
    """A reordered Lean batch must retry the file that actually failed."""
    candidates = [
        (Path("/tmp/A.lean"), "Mathlib.A", "demo"),
        (Path("/tmp/B.lean"), "Mathlib.B", "demo"),
    ]
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        if command[1] == "build":
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        payload = json.loads(kwargs["input"])
        if len(payload) == 2:
            # Deliberately return B before A to exercise module-based matching.
            records = [
                {"module": "Mathlib.B", "hasErrors": True},
                {"module": "Mathlib.A", "hasErrors": False},
            ]
        else:
            assert payload == [
                {"path": "/tmp/B.lean", "module": "Mathlib.B"}
            ]
            records = [{"module": "Mathlib.B", "hasErrors": False}]
        return SimpleNamespace(
            returncode=0,
            stdout="\n".join(json.dumps(record) for record in records),
            stderr="",
        )

    monkeypatch.setattr(inventory_module.subprocess, "run", fake_run)

    records = _scan_candidates(candidates)

    assert [record["module"] for record in records] == [
        "Mathlib.B",
        "Mathlib.A",
    ]
    assert len(calls) == 3

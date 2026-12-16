"""Tests for readable dataset walkthroughs."""

from infoview_data.report import render_theorem_walkthrough


def _record(index: int, token: str, prefix: str, message: str) -> dict:
    return {
        "declaration": {"name": "demo"},
        "cursor": {"index": index, "token_text": token},
        "input": {"context": "import Mathlib\n\n", "prefix": prefix},
        "lean_output": {
            "goals": [],
            "diagnostics": [{"severity": "error", "message": message}],
        },
    }


def test_walkthrough_contains_every_exact_input_and_target() -> None:
    records = [
        _record(0, "by", "theorem demo : True := by", "unsolved goals"),
        _record(1, "trivial", "theorem demo : True := by trivial", "done"),
    ]

    report = render_theorem_walkthrough(records, "demo")

    assert report.count("## Cursor ") == 2
    assert "import Mathlib\n\ntheorem demo : True := by" in report
    assert "theorem demo : True := by trivial" in report
    assert "<DIAGNOSTIC severity=\"error\">\nunsolved goals" in report

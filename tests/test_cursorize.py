"""Tests for canonical EOF-prefix records."""

from infoview_data.annotations import derive_annotations
from infoview_data.cursorize import _decode_json_stream, _tagged_text
from infoview_data.schema import (
    Diagnostic,
    Goal,
    Hypothesis,
    normalize_metavariable_ids,
    render_infoview,
)


def _goal(target: str) -> Goal:
    return Goal(
        hypotheses=(
            Hypothesis(names=("p",), type="Prop", is_let=False, value=None),
        ),
        target=target,
        pretty=f"p : Prop\n⊢ {target}",
    )


def test_render_infoview_marks_goals_and_diagnostics() -> None:
    diagnostic = Diagnostic(severity="error", message="unexpected end of input")
    rendered = render_infoview([_goal("p")], [diagnostic])
    assert "<GOAL>\np : Prop\n⊢ p\n</GOAL>" in rendered
    assert '<DIAGNOSTIC severity="error">' in rendered
    assert render_infoview([], []) == "<NO_GOALS>\n<NO_DIAGNOSTICS>"


def test_prefix_status_distinguishes_incomplete_from_errors() -> None:
    goal = _goal("p").to_lean_dict()
    unsolved = {"severity": "error", "message": "unsolved goals\n⊢ p"}
    parse_error = {"severity": "error", "message": "unexpected end of input"}
    assert derive_annotations({"goals": [goal], "diagnostics": [unsolved]})[
        "status"
    ] == "incomplete"
    assert derive_annotations({"goals": [], "diagnostics": [parse_error]})[
        "status"
    ] == "error"
    assert derive_annotations({"goals": [], "diagnostics": []})["status"] == "complete"


def test_server_json_and_tagged_text_are_normalized() -> None:
    assert _decode_json_stream('{"a": 1}\n{"b": 2}') == [{"a": 1}, {"b": 2}]
    tagged = {
        "append": [
            {"text": "Set "},
            {"tag": [{"info": "ignored"}, {"text": "α"}]},
        ]
    }
    assert _tagged_text(tagged) == "Set α"


def test_metavariable_numbers_are_normalized_consistently() -> None:
    value = {
        "goals": ["⊢ f ?m.42 ?m.7", "⊢ ?m.42"],
        "diagnostics": ["type mismatch at ?m.7"],
    }
    assert normalize_metavariable_ids(value) == {
        "goals": ["⊢ f ?m.0 ?m.1", "⊢ ?m.0"],
        "diagnostics": ["type mismatch at ?m.1"],
    }

"""Tests for the canonical-to-training security boundary."""

from copy import deepcopy

import pytest

from infoview_data.annotations import derive_annotations
from infoview_data.schema import SCHEMA_VERSION
from infoview_data.training import render_training_target, to_training_record
from infoview_data.validation import (
    validate_canonical_records,
    validate_training_records,
)


def _canonical_record() -> dict[str, object]:
    prefix = "theorem demo : True := by"
    lean_output = {
        "goals": [
            {
                "hypotheses": [],
                "target": "True",
                "user_name": None,
                "goal_prefix": "⊢ ",
            }
        ],
        "diagnostics": [
            {"severity": "error", "message": "unsolved goals\n⊢ True"}
        ],
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "id": "record-1",
        "declaration": {"id": "declaration-1"},
        "variant": {"parent_id": "declaration-1"},
        "provenance": {"source_kind": "handwritten"},
        "cursor": {
            "index": 0,
            "token_text": "by",
            "token_start_byte": 0,
            "token_end_byte": 2,
            "declaration_character_offset": len(prefix),
        },
        "input": {"prefix": prefix},
        "lean_output": lean_output,
        "annotations": derive_annotations(lean_output),
    }


def test_training_export_whitelists_only_input_and_lean_output() -> None:
    canonical = _canonical_record()
    validate_canonical_records([canonical])
    training = to_training_record(canonical)

    assert set(training) == {"input", "target"}
    assert training["input"] == canonical["input"]["prefix"]
    assert "⊢ True" in training["target"]
    assert "diagnostic_status_v1" not in training["target"]
    assert "incomplete" not in training["target"]


def test_context_is_prepended_only_to_model_input() -> None:
    canonical = _canonical_record()
    canonical["input"] = {
        "context": "import Mathlib\n\nnamespace Demo\n\n",
        "prefix": canonical["input"]["prefix"],
    }
    validate_canonical_records([canonical])

    training = to_training_record(canonical)

    assert training["input"].startswith("import Mathlib\n\nnamespace Demo")
    assert training["input"].endswith("theorem demo : True := by")
    assert "import Mathlib" not in training["target"]


def test_training_normalizes_only_known_truncation_warnings() -> None:
    lean_output = {
        "goals": [],
        "diagnostics": [
            {
                "severity": "warning",
                "message": (
                    "unclosed sections or namespaces; expected: 'end Set'\n\n"
                    "Note: This linter can be disabled with "
                    "`set_option linter.style.missingEnd false`"
                ),
            },
            {
                "severity": "warning",
                "message": (
                    "'' starts on column 62, but all commands should start at "
                    "the beginning of the line.\n\n"
                    "Note: This linter can be disabled with "
                    "`set_option linter.style.whitespace false`"
                ),
            },
            {
                "severity": "error",
                "message": "unexpected end of input; expected ']'",
            },
        ],
    }

    target = render_training_target(lean_output)

    assert "<MISSING_END>" in target
    assert "<EOF_WHITESPACE>" in target
    assert "end Set" not in target
    assert "column 62" not in target
    assert "unexpected end of input; expected ']'" in target


def test_linter_text_in_an_error_is_not_normalized() -> None:
    message = "set_option linter.style.missingEnd false"
    target = render_training_target(
        {
            "goals": [],
            "diagnostics": [{"severity": "error", "message": message}],
        }
    )
    assert message in target
    assert "<MISSING_END>" not in target


def test_validator_rejects_annotations_inside_lean_output() -> None:
    canonical = deepcopy(_canonical_record())
    canonical["lean_output"]["status"] = "incomplete"
    with pytest.raises(ValueError, match="lean_output"):
        validate_canonical_records([canonical])


def test_validator_rejects_stale_derived_status() -> None:
    canonical = deepcopy(_canonical_record())
    canonical["annotations"]["status"] = "complete"
    with pytest.raises(ValueError, match="do not match Lean output"):
        validate_canonical_records([canonical])


def test_validator_rejects_extra_training_fields() -> None:
    with pytest.raises(ValueError, match="only input and target"):
        validate_training_records(
            [{"input": "by", "target": "<NO_GOALS>", "status": "complete"}]
        )


def test_completion_record_requires_a_genuinely_closed_lean_state() -> None:
    canonical = deepcopy(_canonical_record())
    canonical["input"]["prefix"] += "\n"
    canonical["cursor"] = {
        "kind": "completion",
        "index": 0,
        "token_text": None,
        "token_start_byte": None,
        "token_end_byte": None,
        "declaration_character_offset": len(canonical["input"]["prefix"]),
    }
    canonical["variant"]["kind"] = "base_completion"
    canonical["lean_output"] = {"goals": [], "diagnostics": []}
    canonical["annotations"] = derive_annotations(canonical["lean_output"])

    validate_canonical_records([canonical])
    assert to_training_record(canonical)["target"].startswith("<NO_GOALS>")

    broken = deepcopy(canonical)
    broken["lean_output"] = _canonical_record()["lean_output"]
    broken["annotations"] = derive_annotations(broken["lean_output"])
    with pytest.raises(ValueError, match="still has focused goals"):
        validate_canonical_records([broken])

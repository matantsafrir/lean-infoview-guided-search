"""Tests for sampling transitions from original completed Mathlib proofs."""

from __future__ import annotations

import hashlib
from pathlib import Path

from infoview_data.original_transition import (
    _choose_one_location_per_proof,
    _parent_candidates,
    _select_proofs,
)


def _goal(target: str = "True") -> dict:
    return {
        "goal_prefix": "⊢ ",
        "hypotheses": [],
        "target": target,
        "user_name": None,
    }


def _record(
    parent_id: str,
    source: bytes,
    token: str,
    token_index: int,
    cursor: int,
    *,
    goals: list[dict] | None = None,
    extra_error: str | None = None,
) -> dict:
    goals = [_goal()] if goals is None else goals
    diagnostics = []
    if goals:
        diagnostics.append({"severity": "error", "message": "unsolved goals\n⊢ True"})
    if extra_error is not None:
        diagnostics.append({"severity": "error", "message": extra_error})
    return {
        "id": f"{parent_id}-{token_index}",
        "variant": {"kind": "base_prefix", "parent_id": parent_id},
        "cursor": {
            "kind": "token",
            "index": token_index,
            "token_text": token,
            "file_byte_offset": cursor,
            "declaration_byte_offset": cursor,
        },
        "declaration": {"name": parent_id, "module": "Demo"},
        "input": {
            "context": "import Mathlib\n\n",
            "prefix": source[:cursor].decode(),
        },
        "lean_output": {"goals": goals, "diagnostics": diagnostics},
    }


def test_original_candidates_are_complete_boundaries_in_actual_by_proof(
    tmp_path: Path,
) -> None:
    source = b"theorem demo : True := by\n  intro h\n  exact h"
    source_file = tmp_path / "Demo.lean"
    source_file.write_bytes(source)
    after_by = source.index(b"by") + len(b"by")
    after_intro_word = source.index(b"intro") + len(b"intro")
    after_intro = source.index(b"intro h") + len(b"intro h")
    records = [
        _record("parent", source, "by", 0, after_by),
        _record(
            "parent",
            source,
            "intro",
            1,
            after_intro_word,
            extra_error="unexpected end of input",
        ),
        _record("parent", source, "h", 2, after_intro),
        _record("parent", source, "h", 3, len(source), goals=[]),
    ]

    candidates = _parent_candidates(
        records,
        {"split": "train", "area": "logic"},
        source_file,
        str(source_file),
        source,
        hashlib.sha256(source).hexdigest(),
        max_state_characters=4000,
        max_state_utf8_bytes=2299,
    )

    assert [candidate["cursor"]["index"] for candidate in candidates] == [0, 2]
    assert candidates[0]["transition_boundary"]["after_by"] is True
    assert candidates[1]["transition_boundary"]["after_by"] is False
    assert candidates[1]["initial_code"].endswith("intro h")
    assert candidates[1]["initial_state"].startswith("<GOALS>")


def test_term_proof_is_not_treated_as_a_tactic_boundary(tmp_path: Path) -> None:
    source = b"theorem demo : True := True.intro"
    source_file = tmp_path / "Demo.lean"
    source_file.write_bytes(source)
    records = [_record("parent", source, "True.intro", 0, len(source), goals=[])]

    assert _parent_candidates(
        records,
        {"split": "train", "area": "logic"},
        source_file,
        str(source_file),
        source,
        hashlib.sha256(source).hexdigest(),
        max_state_characters=4000,
        max_state_utf8_bytes=2299,
    ) == []


def test_one_location_per_proof_and_proof_split_sampling_are_reproducible() -> None:
    candidates = []
    for split, proof_count in (("train", 20), ("validation", 3), ("test", 3)):
        for proof in range(proof_count):
            for location in range(3):
                candidates.append(
                    {
                        "checkpoint_id": f"{split}-{proof}-{location}",
                        "parent_id": f"{split}-{proof}",
                        "split": split,
                    }
                )

    first_locations = _choose_one_location_per_proof(candidates, "seed")
    second_locations = _choose_one_location_per_proof(candidates, "seed")
    assert first_locations == second_locations
    assert len(first_locations) == 26
    assert len({item["parent_id"] for item in first_locations}) == 26

    first_sample = _select_proofs(first_locations, 10, "seed")
    second_sample = _select_proofs(second_locations, 10, "seed")
    assert first_sample == second_sample
    assert {
        split: sum(item["split"] == split for item in first_sample)
        for split in ("train", "validation", "test")
    } == {"train": 8, "validation": 1, "test": 1}
    assert all(
        item["selection"]["selected_before_reprover_generation"]
        for item in first_sample
    )

    full_sample = _select_proofs(first_locations, None, "seed")
    assert len(full_sample) == 26
    assert len({item["parent_id"] for item in full_sample}) == 26

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import time

import infoview_data.reprover_pilot as reprover_pilot
from infoview_data.reprover_pilot import (
    _balanced_checkpoint_sample,
    _capped_random_checkpoint_sample,
    _clean_reprover_tactic,
    classify_attempt,
    evaluate_reprover_proposals,
    generate_reprover_proposals,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            json.dump(record, stream)
            stream.write("\n")


def _goal() -> dict:
    return {
        "hypotheses": [],
        "target": "True",
        "pretty": "⊢ True",
        "user_name": None,
        "goal_prefix": "⊢ ",
    }


def _record_with_diagnostics(diagnostics: list[dict]) -> dict:
    return {"lean_output": {"diagnostics": diagnostics}}


def test_reprover_checkpoint_requires_explicit_unsolved_goals() -> None:
    unfinished = _record_with_diagnostics(
        [{"severity": "error", "message": "unsolved goals\n⊢ True"}]
    )
    completed = _record_with_diagnostics(
        [{"severity": "information", "message": "Goals accomplished!"}]
    )
    malformed = _record_with_diagnostics(
        [
            {"severity": "error", "message": "unsolved goals\n⊢ True"},
            {"severity": "error", "message": "unexpected token"},
        ]
    )

    assert reprover_pilot._has_only_unsolved_goal_errors(unfinished) is True
    assert reprover_pilot._has_only_unsolved_goal_errors(completed) is False
    assert reprover_pilot._has_only_unsolved_goal_errors(malformed) is False


def test_balanced_checkpoint_sample_uses_distinct_parents() -> None:
    candidates = []
    for area in ("logic", "set"):
        for phase in ("start", "middle", "late"):
            for index in range(4):
                candidates.append(
                    {
                        "checkpoint_id": f"{area}-{phase}-{index}",
                        "parent_id": f"{area}-{phase}-{index}",
                        "area": area,
                        "phase": phase,
                    }
                )
    selected = _balanced_checkpoint_sample(candidates, 12, "seed")
    assert len(selected) == 12
    assert len({record["parent_id"] for record in selected}) == 12
    cells = {(record["area"], record["phase"]) for record in selected}
    assert cells == {
        (area, phase)
        for area in ("logic", "set")
        for phase in ("start", "middle", "late")
    }


def test_capped_random_sample_preserves_required_and_is_reproducible() -> None:
    candidates = [
        {
            "checkpoint_id": f"checkpoint-{parent}-{index}",
            "parent_id": f"parent-{parent}",
        }
        for parent in range(3)
        for index in range(parent + 2)
    ]
    required = [candidates[0]]
    first = _capped_random_checkpoint_sample(candidates, required, 3, "seed")
    second = _capped_random_checkpoint_sample(candidates, required, 3, "seed")

    assert first == second
    selected = required + first
    counts = {}
    for checkpoint in selected:
        parent = checkpoint["parent_id"]
        counts[parent] = counts.get(parent, 0) + 1
    assert counts == {"parent-0": 2, "parent-1": 3, "parent-2": 3}
    assert required[0] not in first


def test_reprover_marker_cleanup_is_the_only_text_adapter() -> None:
    assert _clean_reprover_tactic("  rw [<a>Nat.add_zero</a>]  ") == "rw [Nat.add_zero]"
    assert _clean_reprover_tactic("```lean\nsimp\n```") == "```lean\nsimp\n```"


def test_generate_proposals_records_ranks_and_duplicates(tmp_path: Path) -> None:
    checkpoints_file = tmp_path / "checkpoints.jsonl"
    proposals_file = tmp_path / "proposals.jsonl"
    _write_jsonl(
        checkpoints_file,
        [
            {
                "checkpoint_id": "checkpoint-1",
                "parent_id": "parent-1",
                "model_input": "⊢ True",
            }
        ],
    )

    def fake_generator(states: list[str], count: int):
        assert states == ["⊢ True"]
        assert count == 2
        return [["exact True.intro", "exact True.intro"]], {"name": "fake"}

    proposals = generate_reprover_proposals(
        checkpoints_file,
        proposals_file,
        candidates_per_state=2,
        generator=fake_generator,
    )
    assert [proposal["rank"] for proposal in proposals] == [1, 2]
    assert proposals[0]["duplicate_within_checkpoint"] is False
    assert proposals[1]["duplicate_within_checkpoint"] is True
    assert proposals_file.is_file()


def test_generation_namespace_keeps_independent_sampling_runs_disjoint(
    tmp_path: Path,
) -> None:
    checkpoints_file = tmp_path / "checkpoints.jsonl"
    _write_jsonl(
        checkpoints_file,
        [
            {
                "checkpoint_id": "checkpoint-1",
                "parent_id": "parent-1",
                "model_input": "⊢ True",
            }
        ],
    )

    def fake_generator(_states: list[str], _count: int):
        return [["simp"]], {"name": "fake"}

    first = generate_reprover_proposals(
        checkpoints_file,
        tmp_path / "first.jsonl",
        candidates_per_state=1,
        proposal_namespace="sample-a",
        generator=fake_generator,
    )
    second = generate_reprover_proposals(
        checkpoints_file,
        tmp_path / "second.jsonl",
        candidates_per_state=1,
        proposal_namespace="sample-b",
        generator=fake_generator,
    )

    assert first[0]["proposal_id"] != second[0]["proposal_id"]
    assert first[0]["proposal_namespace"] == "sample-a"


def test_attempt_classification_distinguishes_useful_failure_shapes() -> None:
    open_output = {
        "goals": [_goal()],
        "diagnostics": [{"severity": "error", "message": "unsolved goals\n⊢ True"}],
    }
    closed_output = {"goals": [], "diagnostics": []}
    tactic_failure = {
        "goals": [_goal()],
        "diagnostics": [
            {"severity": "error", "message": "tactic 'assumption' failed"},
            {"severity": "error", "message": "unsolved goals\n⊢ True"},
        ],
    }
    unknown = {
        "goals": [_goal()],
        "diagnostics": [{"severity": "error", "message": "unknown identifier 'oldLemma'"}],
    }
    syntax = {
        "goals": [_goal()],
        "diagnostics": [{"severity": "error", "message": "unexpected token ']'"}],
    }
    assert classify_attempt("skip", open_output)["category"] == "accepted_with_open_goals"
    assert classify_attempt("trivial", closed_output)["category"] == "accepted_closed_goal"
    assert classify_attempt("assumption", tactic_failure)["category"] == "recognized_tactic_failure"
    assert classify_attempt("exact oldLemma", unknown)["category"] == "unknown_name_or_tactic"
    assert classify_attempt("rw ]", syntax)["category"] == "invalid_syntax"
    assert classify_attempt("", open_output)["category"] == "invalid_syntax"
    assert classify_attempt("simp", None, "timeout")["category"] == "system_error"


def test_unsolved_diagnostic_prevents_false_closed_goal_label() -> None:
    # Lean can report no focused goals while another case remains.  The EOF
    # diagnostic is authoritative in that situation.
    output = {
        "goals": [],
        "diagnostics": [
            {
                "severity": "error",
                "message": "unsolved goals\ncase remaining\n⊢ True",
            }
        ],
    }
    analysis = classify_attempt("case first => simp", output)
    assert analysis["category"] == "accepted_with_open_goals"
    assert analysis["has_unsolved_goals_diagnostic"] is True


def test_default_lean_evaluation_parallelizes_batches_without_reordering(
    monkeypatch,
) -> None:
    attempts = [{"proposal_id": f"proposal-{index}"} for index in range(7)]
    observed_batches: list[list[str]] = []

    def fake_run(*args, **kwargs):
        return None

    def fake_evaluate_batch(batch: list[dict]) -> list[dict]:
        identifiers = [attempt["proposal_id"] for attempt in batch]
        observed_batches.append(identifiers)
        # Make the first batch finish last to ensure completion order differs
        # from result order.
        if identifiers[0] == "proposal-0":
            time.sleep(0.02)
        return [{"proposal_id": identifier} for identifier in identifiers]

    monkeypatch.setenv("INFOVIEW_LEAN_WORKERS", "3")
    monkeypatch.setattr(reprover_pilot.subprocess, "run", fake_run)
    monkeypatch.setattr(reprover_pilot, "_evaluate_lean_batch", fake_evaluate_batch)

    results = reprover_pilot._default_lean_evaluation(attempts, batch_size=3)

    assert sorted(observed_batches) == [
        ["proposal-0", "proposal-1", "proposal-2"],
        ["proposal-3", "proposal-4", "proposal-5"],
        ["proposal-6"],
    ]
    assert [result["proposal_id"] for result in results] == [
        attempt["proposal_id"] for attempt in attempts
    ]


def test_default_lean_evaluation_groups_sources_and_restores_order(
    monkeypatch,
) -> None:
    attempts = [
        {"proposal_id": "a-1", "_source_file": "A.lean"},
        {"proposal_id": "b-1", "_source_file": "B.lean"},
        {"proposal_id": "a-2", "_source_file": "A.lean"},
        {"proposal_id": "b-2", "_source_file": "B.lean"},
    ]
    observed_batches = []

    monkeypatch.setattr(reprover_pilot.subprocess, "run", lambda *args, **kwargs: None)

    def fake_evaluate_batch(batch: list[dict]) -> list[dict]:
        identifiers = [attempt["proposal_id"] for attempt in batch]
        observed_batches.append(identifiers)
        return [{"proposal_id": identifier} for identifier in identifiers]

    monkeypatch.setattr(reprover_pilot, "_evaluate_lean_batch", fake_evaluate_batch)
    results = reprover_pilot._default_lean_evaluation(attempts, batch_size=10)

    assert observed_batches == [["a-1", "a-2"], ["b-1", "b-2"]]
    assert [result["proposal_id"] for result in results] == [
        "a-1",
        "b-1",
        "a-2",
        "b-2",
    ]


def test_evaluation_is_analysis_only_and_preserves_lean_output(tmp_path: Path) -> None:
    source_file = tmp_path / "Demo.lean"
    source_text = "theorem demo : True := by"
    source_file.write_text(source_text, encoding="utf-8")
    source_bytes = source_text.encode()
    checkpoint = {
        "schema_version": "1.0.0",
        "checkpoint_id": "checkpoint-1",
        "source_record_id": "record-1",
        "parent_id": "parent-1",
        "split": "train",
        "area": "logic",
        "phase": "start",
        "declaration": {"name": "demo", "module": "Demo"},
        "cursor": {"file_byte_offset": len(source_bytes)},
        "source": {
            "file": str(source_file),
            "sha256": hashlib.sha256(source_bytes).hexdigest(),
            "prefix_sha256": hashlib.sha256(source_bytes).hexdigest(),
            "declaration_start_byte": 0,
            "continuation_separator": "\n  ",
        },
        "model_input": "⊢ True",
        "original_lean_output": {"goals": [_goal()], "diagnostics": []},
    }
    model = {
        "name": "fake-reprover",
        "requested_revision": "test",
        "resolved_revision": "abc",
        "generation": {"method": "deterministic_beam_search"},
    }
    proposal = {
        "schema_version": "1.0.0",
        "proposal_id": "proposal-1",
        "checkpoint_id": "checkpoint-1",
        "parent_id": "parent-1",
        "rank": 1,
        "raw_tactic": "exact True.intro",
        "tactic": "exact True.intro",
        "duplicate_within_checkpoint": False,
        "model": model,
    }
    checkpoints_file = tmp_path / "checkpoints.jsonl"
    proposals_file = tmp_path / "proposals.jsonl"
    results_file = tmp_path / "results.jsonl"
    summary_file = tmp_path / "summary.json"
    report_file = tmp_path / "report.md"
    _write_jsonl(checkpoints_file, [checkpoint])
    _write_jsonl(proposals_file, [proposal])

    def fake_evaluator(attempts: list[dict], batch_size: int):
        assert batch_size == 7
        assert attempts[0]["_source_bytes"].decode().endswith("\n  exact True.intro")
        return [{"lean_output": {"goals": [], "diagnostics": []}}]

    summary = evaluate_reprover_proposals(
        checkpoints_file,
        proposals_file,
        results_file,
        summary_file,
        report_file,
        lean_batch_size=7,
        evaluator=fake_evaluator,
    )
    assert summary["purpose"] == "analysis_only_not_training_data"
    assert summary["counts"]["outcomes"] == {"accepted_closed_goal": 1}
    result = json.loads(results_file.read_text(encoding="utf-8"))
    assert result["lean_output"] == {"goals": [], "diagnostics": []}
    assert "automatically added" in report_file.read_text(encoding="utf-8")

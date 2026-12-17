"""Tests for paired ordinary and transition-probe-guided ReProver search."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from infoview_data.guided_search import (
    evaluate_paired_search_round,
    finalize_paired_search_part,
    generate_paired_search_round,
    initialize_paired_search_parts,
    merge_paired_search_parts,
    select_classifier_layer,
)
from infoview_data.reprover_pilot import _clean_reprover_tactic


def test_reprover_tactic_cleaning_rejects_untrusted_proof_placeholders() -> None:
    assert _clean_reprover_tactic("sorry") == ""
    assert _clean_reprover_tactic("by\n  admit") == ""
    assert _clean_reprover_tactic("exact (by sorry)") == ""
    assert _clean_reprover_tactic("exact sorryAx True true") == ""
    assert _clean_reprover_tactic("<a>exact True.intro</a>") == "exact True.intro"


def _goal(target: str) -> dict:
    return {
        "goal_prefix": "⊢ ",
        "hypotheses": [],
        "target": target,
        "user_name": None,
    }


def _open_output(target: str) -> dict:
    return {
        "goals": [_goal(target)],
        "diagnostics": [
            {"severity": "error", "message": f"unsolved goals\n⊢ {target}"}
        ],
    }


def _checkpoint(source_file: Path) -> dict:
    source = b"theorem demo : True := by"
    source_file.write_bytes(source)
    return {
        "checkpoint_id": "checkpoint-0",
        "source_record_id": "record-0",
        "parent_id": "parent-0",
        "split": "validation",
        "area": "logic",
        "phase": "start",
        "initial_code": source.decode(),
        "cursor": {
            "token_text": "by",
            "file_byte_offset": len(source),
        },
        "declaration": {"name": "demo", "module": "Demo"},
        "source": {
            "file": str(source_file),
            "sha256": hashlib.sha256(source).hexdigest(),
            "prefix_sha256": hashlib.sha256(source).hexdigest(),
            "declaration_start_byte": 0,
            "continuation_separator": "\n  ",
        },
        "model_input": "⊢ True",
        "original_lean_output": _open_output("True"),
    }


class _FakeScorer:
    selection = {
        "layer": 11,
        "selection_method": "validation_only",
    }

    def __call__(self, codes: list[str]) -> list[str]:
        labels = {
            "bad": "error",
            "advance": "changed_open",
            "noop": "unchanged",
            "other": "error",
            "bad2": "error",
            "close": "closed",
            "child_bad": "error",
            "child_noop": "unchanged",
            "child_other": "error",
            "child_bad2": "error",
        }
        return [labels[code.rsplit(None, 1)[-1]] for code in codes]


def test_guidance_only_reorders_shared_candidates_and_saves_a_call(
    tmp_path: Path,
) -> None:
    run = tmp_path / "run"
    checkpoint = _checkpoint(tmp_path / "Demo.lean")
    initialize_paired_search_parts(
        [checkpoint],
        run,
        parts=1,
        candidates_per_state=5,
        lean_call_budget=10,
        max_rounds=2,
        budgets=(2, 3, 10),
    )
    generator_inputs: list[list[str]] = []

    def generator(states: list[str], count: int):
        assert count == 5
        generator_inputs.append(states)
        generated = []
        for state in states:
            if state == "⊢ True":
                generated.append(["bad", "advance", "noop", "other", "bad2"])
            elif state == "⊢ Child":
                generated.append(
                    ["close", "child_bad", "child_noop", "child_other", "child_bad2"]
                )
            else:  # pragma: no cover - makes an unexpected state explicit
                raise AssertionError(state)
        return generated, {"name": "fake-reprover"}

    outputs = {
        "bad": {
            "goals": [_goal("True")],
            "diagnostics": [{"severity": "error", "message": "tactic failed"}],
        },
        "advance": _open_output("Child"),
        "noop": _open_output("True"),
        "other": {
            "goals": [_goal("True")],
            "diagnostics": [{"severity": "error", "message": "tactic failed"}],
        },
        "bad2": {
            "goals": [_goal("True")],
            "diagnostics": [{"severity": "error", "message": "tactic failed"}],
        },
        "close": {"goals": [], "diagnostics": []},
    }

    def evaluator(attempts: list[dict], batch_size: int) -> list[dict]:
        assert batch_size == 50
        return [
            {"lean_output": outputs[attempt["tactic"]], "system_error": None}
            for attempt in attempts
        ]

    part = run / "parts" / "part-00"
    first_generation = generate_paired_search_round(
        part,
        round_index=0,
        generator=generator,
        scorer=_FakeScorer(),
    )
    assert first_generation["unique_reprover_generations"] == 1
    assert first_generation["guided_candidates_scored"] == 5
    evaluate_paired_search_round(part, round_index=0, evaluator=evaluator)

    second_generation = generate_paired_search_round(
        part,
        round_index=1,
        generator=generator,
        scorer=_FakeScorer(),
    )
    assert second_generation["unique_reprover_generations"] == 1
    evaluate_paired_search_round(part, round_index=1, evaluator=evaluator)

    part_summary = finalize_paired_search_part(part)
    assert part_summary["policies"]["baseline"]["solved"] == 1
    assert part_summary["policies"]["guided"]["solved"] == 1
    assert part_summary["policies"]["baseline"]["total_logical_lean_calls"] == 3
    assert part_summary["policies"]["guided"]["total_logical_lean_calls"] == 2
    assert part_summary["physical_lean_evaluations"] == 4
    assert generator_inputs == [["⊢ True"], ["⊢ Child"]]

    state = json.loads((part / "state.json").read_text(encoding="utf-8"))
    cached_pools = list(state["generation_cache"].values())
    assert len(cached_pools) == 2
    assert all(len(pool) == 5 for pool in cached_pools)

    merged = merge_paired_search_parts(
        run, report_file=tmp_path / "paired-search.md"
    )
    assert merged["budget_curve"] == [
        {
            "lean_call_budget": 2,
            "baseline_solved": 0,
            "guided_solved": 1,
            "difference": 1,
        },
        {
            "lean_call_budget": 3,
            "baseline_solved": 1,
            "guided_solved": 1,
            "difference": 0,
        },
        {
            "lean_call_budget": 10,
            "baseline_solved": 1,
            "guided_solved": 1,
            "difference": 0,
        },
    ]
    assert (tmp_path / "paired-search.md").is_file()


def test_classifier_layer_selection_uses_validation_not_test(tmp_path: Path) -> None:
    root = tmp_path / "probes"
    layers = (
        (0, "embedding", 0.80, 0.50),
        (1, "transformer_layer_1", 0.70, 0.99),
    )
    for layer, name, validation_score, test_score in layers:
        directory = root / "sft" / f"layer-{layer:02d}"
        directory.mkdir(parents=True)
        (directory / "results.json").write_text(
            json.dumps(
                {
                    "representation_name": name,
                    "regularization_selection": {
                        "selected_inverse_strength_C": 0.1,
                        "validation_balanced_accuracy_by_C": {
                            "0.1": validation_score
                        },
                    },
                    "evaluation": {
                        "natural_test": {"balanced_accuracy": test_score}
                    },
                    "artifacts": {"weights": "unused"},
                }
            ),
            encoding="utf-8",
        )

    selected = select_classifier_layer(root)

    assert selected["layer"] == 0
    assert selected["validation_balanced_accuracy"] == 0.80


def test_empty_candidate_pool_terminates_instead_of_regenerating(
    tmp_path: Path,
) -> None:
    run = tmp_path / "empty-run"
    initialize_paired_search_parts(
        [_checkpoint(tmp_path / "Empty.lean")],
        run,
        parts=1,
        candidates_per_state=5,
        lean_call_budget=5,
        max_rounds=1,
        budgets=(5,),
    )
    part = run / "parts" / "part-00"
    generate_paired_search_round(
        part,
        round_index=0,
        generator=lambda states, count: ([[''] * count], {"name": "empty"}),
        scorer=lambda codes: (_ for _ in ()).throw(AssertionError(codes)),
    )
    assert evaluate_paired_search_round(
        part,
        round_index=0,
        evaluator=lambda attempts, batch_size: [],
    ) == []
    summary = finalize_paired_search_part(part)
    assert summary["policies"]["baseline"]["statuses"] == {"dead_end": 1}
    assert summary["policies"]["guided"]["statuses"] == {"dead_end": 1}


def test_unanimous_bad_policy_prunes_branch_and_audits_false_prune(
    tmp_path: Path,
) -> None:
    run = tmp_path / "pruning-run"
    checkpoint = _checkpoint(tmp_path / "Pruning.lean")
    initialize_paired_search_parts(
        [checkpoint],
        run,
        parts=1,
        candidates_per_state=5,
        lean_call_budget=10,
        max_rounds=2,
        budgets=(5, 10),
        include_pruning_policy=True,
    )

    def generator(states: list[str], count: int):
        pools = []
        for state in states:
            if state == "⊢ True":
                pools.append(["bad", "advance", "noop", "other", "bad2"])
            elif state == "⊢ Child":
                pools.append(
                    ["close", "child_bad", "child_noop", "child_other", "child_bad2"]
                )
            else:  # pragma: no cover
                raise AssertionError(state)
        return pools, {"name": "fake-reprover", "count": count}

    class AllBadScorer:
        selection = {"layer": 11, "selection_method": "validation_only"}

        def __call__(self, codes: list[str]) -> list[str]:
            return ["error"] * len(codes)

    outputs = {
        "bad": {
            "goals": [_goal("True")],
            "diagnostics": [{"severity": "error", "message": "failed"}],
        },
        "advance": _open_output("Child"),
        "noop": _open_output("True"),
        "other": {
            "goals": [_goal("True")],
            "diagnostics": [{"severity": "error", "message": "failed"}],
        },
        "bad2": {
            "goals": [_goal("True")],
            "diagnostics": [{"severity": "error", "message": "failed"}],
        },
        "close": {"goals": [], "diagnostics": []},
    }

    def evaluator(attempts: list[dict], batch_size: int) -> list[dict]:
        return [
            {"lean_output": outputs[attempt["tactic"]], "system_error": None}
            for attempt in attempts
        ]

    part = run / "parts" / "part-00"
    generate_paired_search_round(
        part, round_index=0, generator=generator, scorer=AllBadScorer()
    )
    evaluate_paired_search_round(part, round_index=0, evaluator=evaluator)
    generate_paired_search_round(
        part, round_index=1, generator=generator, scorer=AllBadScorer()
    )
    evaluate_paired_search_round(part, round_index=1, evaluator=evaluator)
    summary = finalize_paired_search_part(part)

    assert summary["policies"]["baseline"]["solved"] == 1
    assert summary["policies"]["guided"]["solved"] == 1
    assert summary["policies"]["guided_pruned"]["solved"] == 0
    assert summary["policies"]["guided_pruned"]["total_logical_lean_calls"] == 0
    assert summary["pruning_audit"]["nodes_pruned"] == 1
    assert summary["pruning_audit"]["safe_prunes"] == 0
    assert summary["pruning_audit"]["unsafe_prunes"] == 1
    assert summary["pruning_audit"]["candidate_actual_outcomes"] == {
        "changed_open": 1,
        "error": 3,
        "unchanged": 1,
    }
    audits = list(
        map(
            json.loads,
            (part / "pruning_audits.jsonl").read_text(encoding="utf-8").splitlines(),
        )
    )
    assert audits[0]["safe_to_prune"] is False

    merged = merge_paired_search_parts(
        run, report_file=tmp_path / "pruning-report.md"
    )
    assert merged["pruning_audit"]["unsafe_prunes"] == 1
    assert "Unanimous-bad pruning audit" in (
        tmp_path / "pruning-report.md"
    ).read_text(encoding="utf-8")

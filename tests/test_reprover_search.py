"""Tests for ReProver-guided mid-proof search trajectory collection."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from infoview_data.reprover_search import (
    evaluate_reprover_search_round,
    finalize_reprover_search,
    generate_reprover_search_round,
    prepare_reprover_search,
    select_search_theorems,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )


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


def _checkpoint(
    index: int,
    source_file: Path,
    *,
    split: str = "train",
    area: str = "logic",
) -> dict:
    source = f"theorem demo{index} : True := by".encode()
    source_file.write_bytes(source)
    return {
        "checkpoint_id": f"checkpoint-{index}",
        "source_record_id": f"record-{index}",
        "parent_id": f"parent-{index}",
        "split": split,
        "area": area,
        "phase": "start",
        "cursor": {
            "token_text": "by",
            "file_byte_offset": len(source),
        },
        "declaration": {"name": f"demo{index}", "module": "Demo"},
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


def test_selection_is_split_stratified_and_parent_distinct(tmp_path: Path) -> None:
    records = []
    for split, count in (("train", 12), ("validation", 3), ("test", 3)):
        for index in range(count):
            record = _checkpoint(
                len(records),
                tmp_path / f"Demo{len(records)}.lean",
                split=split,
                area="logic" if index % 2 == 0 else "set",
            )
            records.append(record)
    records.append(
        {
            **records[0],
            "checkpoint_id": "not-a-start",
            "parent_id": "not-a-start-parent",
            "phase": "middle",
        }
    )
    source = tmp_path / "checkpoints.jsonl"
    _write_jsonl(source, records)

    selected = select_search_theorems(source, count=10, seed="test-seed")

    assert len(selected) == 10
    assert {split: sum(item["split"] == split for item in selected) for split in ("train", "validation", "test")} == {
        "train": 8,
        "validation": 1,
        "test": 1,
    }
    assert len({item["parent_id"] for item in selected}) == 10
    assert all(item["phase"] == "start" for item in selected)


def test_search_branches_and_finalizes_a_real_middle_state(tmp_path: Path) -> None:
    checkpoint = _checkpoint(0, tmp_path / "Demo.lean")
    source = tmp_path / "checkpoints.jsonl"
    _write_jsonl(source, [checkpoint])
    run = tmp_path / "run"
    prepare_reprover_search(
        source,
        run,
        theorem_count=1,
        candidates_per_state=5,
        max_expansions=2,
        qwen_prefixes={checkpoint["source_record_id"]: "MODEL PREFIX := by"},
    )

    round_zero = ["bad0", "skip0", "left", "right", "left"]
    pending = generate_reprover_search_round(
        run,
        round_index=0,
        generator=lambda states, count: ([round_zero], {"name": "fake"}),
    )
    assert len(pending["expansions"]) == 1
    assert len(pending["expansions"][0]["proposals"]) == 4

    outputs = {
        "bad0": {
            "goals": [_goal("True")],
            "diagnostics": [{"severity": "error", "message": "tactic failed"}],
        },
        "skip0": _open_output("True"),
        "left": _open_output("False"),
        "right": _open_output("P"),
        "bad1": {
            "goals": [_goal("False")],
            "diagnostics": [{"severity": "error", "message": "tactic failed"}],
        },
        "skip1": _open_output("False"),
        "deeper": _open_output("Q"),
        "close": {"goals": [], "diagnostics": []},
    }

    def evaluator(attempts: list[dict], batch_size: int) -> list[dict]:
        assert batch_size == 50
        return [
            {"lean_output": outputs[attempt["tactic"]], "system_error": None}
            for attempt in attempts
        ]

    evaluate_reprover_search_round(
        run, round_index=0, evaluator=evaluator
    )
    state = json.loads((run / "state.json").read_text())
    frontier = state["searches"][0]["frontier"]
    assert [node["current_state"] for node in frontier] == ["⊢ False", "⊢ P"]
    assert all(node["depth"] == 1 for node in frontier)

    round_one = ["bad1", "skip1", "deeper", "close", "close"]
    pending = generate_reprover_search_round(
        run,
        round_index=1,
        generator=lambda states, count: ([round_one], {"name": "fake"}),
    )
    assert pending["expansions"][0]["node"]["current_state"] == "⊢ False"
    evaluate_reprover_search_round(
        run, round_index=1, evaluator=evaluator
    )

    summary = finalize_reprover_search(
        run, report_file=tmp_path / "report.md"
    )
    assert summary["counts"]["selected_states"] == 1
    assert summary["counts"]["examples"] == 4
    assert summary["counts"]["labels"] == {
        "changed_open": 1,
        "closed": 1,
        "error": 1,
        "unchanged": 1,
    }
    examples = [
        json.loads(line)
        for line in (run / "examples.jsonl").read_text().splitlines()
    ]
    assert all(example["node_depth"] == 1 for example in examples)
    assert all("left" in example["input_code"] for example in examples)
    assert {example["tactic"] for example in examples} == {
        "bad1",
        "skip1",
        "deeper",
        "close",
    }
    assert (tmp_path / "report.md").is_file()

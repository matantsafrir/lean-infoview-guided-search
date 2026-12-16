from __future__ import annotations

import json
from pathlib import Path

from infoview_data.reprover_scale import (
    combine_reprover_runs,
    merge_reprover_evaluation,
    partition_reprover_evaluation,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            json.dump(record, stream)
            stream.write("\n")


def _checkpoint(index: int, source_file: str) -> dict:
    return {
        "checkpoint_id": f"checkpoint-{index}",
        "parent_id": f"parent-{index}",
        "source": {"file": source_file, "prefix_sha256": f"prefix-{index}"},
        "area": "logic",
        "phase": "start",
        "selection": {"method": "test"},
    }


def _proposal(checkpoint: dict, rank: int) -> dict:
    return {
        "proposal_id": f"proposal-{checkpoint['checkpoint_id']}-{rank}",
        "checkpoint_id": checkpoint["checkpoint_id"],
        "parent_id": checkpoint["parent_id"],
        "rank": rank,
        "raw_tactic": "skip",
        "tactic": "skip",
        "duplicate_within_checkpoint": rank > 1,
        "model": {
            "name": "fake",
            "requested_revision": "test",
            "resolved_revision": "test",
            "generation": {"method": "test"},
        },
    }


def _result(checkpoint: dict, proposal: dict) -> dict:
    return {
        **proposal,
        "declaration": {"name": checkpoint["checkpoint_id"]},
        "area": checkpoint["area"],
        "phase": checkpoint["phase"],
        "model_input": "⊢ True",
        "attempted_source_sha256": proposal["proposal_id"],
        "lean_environment": {},
        "lean_output": {
            "goals": [],
            "diagnostics": [],
        },
        "system_error": None,
    }


def test_partition_and_merge_are_complete_disjoint_and_ordered(tmp_path: Path) -> None:
    checkpoints = [
        _checkpoint(0, "A.lean"),
        _checkpoint(1, "B.lean"),
        _checkpoint(2, "A.lean"),
    ]
    proposals = [
        _proposal(checkpoint, rank)
        for checkpoint in checkpoints
        for rank in range(1, 6)
    ]
    checkpoints_file = tmp_path / "checkpoints.jsonl"
    proposals_file = tmp_path / "proposals.jsonl"
    parts_dir = tmp_path / "parts"
    _write_jsonl(checkpoints_file, checkpoints)
    _write_jsonl(proposals_file, proposals)

    plan = partition_reprover_evaluation(
        checkpoints_file,
        proposals_file,
        parts_dir,
        part_count=2,
        lean_batch_size=5,
    )
    assert plan["totals"] == {
        "source_files": 2,
        "checkpoints": 3,
        "proposals": 15,
    }
    assert sum(part["proposals"] for part in plan["parts"]) == 15
    sources = [source for part in plan["parts"] for source in part["source_files"]]
    assert sorted(sources) == ["A.lean", "B.lean"]

    checkpoint_by_id = {item["checkpoint_id"]: item for item in checkpoints}
    for part in plan["parts"]:
        part_dir = parts_dir / part["directory"]
        part_proposals = [
            json.loads(line)
            for line in (part_dir / "proposals.jsonl").read_text().splitlines()
        ]
        _write_jsonl(
            part_dir / "results.jsonl",
            [
                _result(checkpoint_by_id[item["checkpoint_id"]], item)
                for item in part_proposals
            ],
        )

    results_file = tmp_path / "results.jsonl"
    summary = merge_reprover_evaluation(
        checkpoints_file,
        proposals_file,
        parts_dir,
        results_file,
        tmp_path / "summary.json",
        tmp_path / "report.md",
    )
    merged_ids = [
        json.loads(line)["proposal_id"]
        for line in results_file.read_text().splitlines()
    ]
    assert merged_ids == [item["proposal_id"] for item in proposals]
    assert summary["counts"]["proposals"] == 15


def test_combine_runs_follows_authoritative_checkpoint_order(tmp_path: Path) -> None:
    checkpoints = [_checkpoint(0, "A.lean"), _checkpoint(1, "B.lean")]
    full_checkpoints = tmp_path / "full-checkpoints.jsonl"
    _write_jsonl(full_checkpoints, checkpoints)
    for index, checkpoint in enumerate(reversed(checkpoints)):
        run_dir = tmp_path / f"run-{index}"
        proposals = [_proposal(checkpoint, rank) for rank in range(1, 6)]
        _write_jsonl(run_dir / "checkpoints.jsonl", [checkpoint])
        _write_jsonl(run_dir / "proposals.jsonl", proposals)
        _write_jsonl(
            run_dir / "results.jsonl",
            [_result(checkpoint, proposal) for proposal in proposals],
        )

    proposals_file = tmp_path / "combined-proposals.jsonl"
    summary = combine_reprover_runs(
        full_checkpoints,
        [tmp_path / "run-0", tmp_path / "run-1"],
        proposals_file,
        tmp_path / "combined-results.jsonl",
        tmp_path / "combined-summary.json",
        tmp_path / "combined-report.md",
    )
    combined = [json.loads(line) for line in proposals_file.read_text().splitlines()]
    assert [item["checkpoint_id"] for item in combined[:5]] == [
        "checkpoint-0"
    ] * 5
    assert summary["counts"]["checkpoints"] == 2
    assert summary["counts"]["proposals"] == 10

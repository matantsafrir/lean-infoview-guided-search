"""Tests for reproducible theorem-level dataset splitting."""

from collections import Counter
import json
from pathlib import Path

from infoview_data.annotations import derive_annotations
from infoview_data.schema import SCHEMA_VERSION
from infoview_data.split import (
    DEFAULT_SPLIT_RATIOS,
    _allocate_counts,
    _assign_parent_ids,
    split_positive_dataset,
)


def _completion_record(index: int) -> dict[str, object]:
    prefix = f"theorem demo{index} : True := by\n  trivial\n"
    lean_output = {"goals": [], "diagnostics": []}
    return {
        "schema_version": SCHEMA_VERSION,
        "id": f"record-{index}",
        "declaration": {
            "id": f"parent-{index}",
            "name": f"InfoviewFixtures.demo{index}",
            "module": "InfoviewFixtures.Basic",
            "kind": "theorem",
            "proof_kind": "simple",
        },
        "variant": {
            "kind": "base_completion",
            "parent_id": f"parent-{index}",
        },
        "provenance": {"source_kind": "library"},
        "cursor": {
            "kind": "completion",
            "index": 0,
            "token_text": None,
            "token_start_byte": None,
            "token_end_byte": None,
            "declaration_character_offset": len(prefix),
        },
        "input": {"prefix": prefix},
        "lean_output": lean_output,
        "annotations": derive_annotations(lean_output),
    }


def test_exact_split_counts_use_largest_remainder() -> None:
    assert _allocate_counts(9_511, DEFAULT_SPLIT_RATIOS) == {
        "train": 7_609,
        "validation": 951,
        "test": 951,
    }


def test_hash_assignment_is_deterministic_and_parent_disjoint() -> None:
    parent_ids = [f"parent-{index}" for index in range(10)]
    first = _assign_parent_ids(parent_ids, "test-seed")
    second = _assign_parent_ids(list(reversed(parent_ids)), "test-seed")

    assert first == second
    assert set(first) == set(parent_ids)
    assert Counter(first.values()) == {"train": 8, "validation": 1, "test": 1}


def test_split_command_writes_complete_parent_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "name": "split_fixture",
                "files": [
                    {
                        "module": "InfoviewFixtures.Basic",
                        "file": "lean/InfoviewFixtures/Basic.lean",
                        "area": "logic",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    canonical = (
        tmp_path
        / "shards"
        / "InfoviewFixtures"
        / "Basic"
        / "canonical.jsonl"
    )
    canonical.parent.mkdir(parents=True)
    with canonical.open("w", encoding="utf-8") as stream:
        for index in range(10):
            json.dump(_completion_record(index), stream)
            stream.write("\n")

    assignments = tmp_path / "assignments.jsonl"
    summary_file = tmp_path / "summary.json"
    report = tmp_path / "report.md"
    summary = split_positive_dataset(
        manifest,
        tmp_path / "shards",
        assignments,
        summary_file,
        report,
        seed="test-seed",
    )

    assignment_records = [
        json.loads(line) for line in assignments.read_text().splitlines()
    ]
    assert summary["state"] == "complete"
    assert summary["coverage"] == {
        "proofs": 10,
        "records": 10,
        "assigned_proofs": 10,
        "assigned_records": 10,
        "cross_split_parent_overlap": 0,
    }
    assert Counter(record["split"] for record in assignment_records) == {
        "train": 8,
        "validation": 1,
        "test": 1,
    }
    assert len({record["parent_id"] for record in assignment_records}) == 10
    assert json.loads(summary_file.read_text())["assignments"]["parents"] == 10
    assert "Cross-split parent overlap: 0" in report.read_text()

"""Tests for deterministic parallel corpus partitioning and validation."""

import json
from pathlib import Path

import infoview_data.shards as shards
from infoview_data.parallel import write_manifest_parts
from infoview_data.shards import load_corpus_manifest, validate_mathlib_shards


def test_manifest_partitions_are_balanced_complete_and_disjoint(
    tmp_path,
) -> None:
    manifest_file = Path("manifests/elementary_discrete_math.json")
    manifest = load_corpus_manifest(manifest_file)
    inventory_file = tmp_path / "inventory.json"
    inventory_file.write_text(
        json.dumps(
            {
                "manifest": {"fingerprint": manifest.fingerprint},
                "totals": {"expected_prefix_records": 0},
                "files": [
                    {"module": entry.module, "expected_prefix_records": 0}
                    for entry in manifest.entries
                ],
            }
        )
        + "\n"
    )
    plan = write_manifest_parts(
        manifest_file,
        inventory_file,
        tmp_path,
        part_count=16,
        per_file_overhead=200,
    )

    assert plan["part_count"] == 16
    assert plan["source_manifest"]["files"] == 281
    assert plan["source_inventory"]["expected_records"] == 0
    assert sum(part["files"] for part in plan["parts"]) == 281
    assert sum(part["expected_records"] for part in plan["parts"]) == 0
    modules = [
        module for part in plan["parts"] for module in part["modules"]
    ]
    assert len(modules) == len(set(modules)) == 281
    work = [part["estimated_work_units"] for part in plan["parts"]]
    assert max(work) - min(work) <= 200

    child_entries = []
    for part in plan["parts"]:
        child = load_corpus_manifest(tmp_path / part["manifest"])
        assert len(child.entries) == part["files"]
        child_entries.extend(entry.module for entry in child.entries)
    assert sorted(child_entries) == sorted(modules)


def _fixture_inventory(path: Path, fingerprint: str) -> None:
    path.write_text(
        json.dumps(
            {
                "manifest": {"fingerprint": fingerprint},
                "totals": {
                    "eligible_declarations": 1,
                    "expected_token_prefix_records": 2,
                    "expected_completion_records": 1,
                    "expected_prefix_records": 3,
                },
                "files": [
                    {
                        "module": "InfoviewFixtures.ProofForms",
                        "eligible_declarations": 1,
                        "expected_token_prefix_records": 2,
                        "expected_completion_records": 1,
                        "expected_prefix_records": 3,
                    }
                ],
            }
        )
        + "\n"
    )


def test_full_shard_validation_checks_inventory_counts(
    tmp_path, monkeypatch
) -> None:
    manifest_file = Path("manifests/proof_forms_fixture.json")
    manifest = load_corpus_manifest(manifest_file)
    inventory_file = tmp_path / "inventory.json"
    _fixture_inventory(inventory_file, manifest.fingerprint)
    status = {
        "selected_declarations": 1,
        "token_prefix_records": 2,
        "completion_records": 1,
        "records": 3,
    }
    monkeypatch.setattr(shards, "_environment_fingerprint", lambda: "env")
    monkeypatch.setattr(
        shards,
        "_complete_status_is_valid",
        lambda *_args: (True, status),
    )

    summary = validate_mathlib_shards(
        manifest_file,
        inventory_file,
        tmp_path / "shards",
        tmp_path / "validation.json",
    )

    assert summary["state"] == "complete"
    assert summary["files_valid"] == 1
    assert summary["records"] == 3

    status["records"] = 2
    summary = validate_mathlib_shards(
        manifest_file,
        inventory_file,
        tmp_path / "shards",
        tmp_path / "validation.json",
    )
    assert summary["state"] == "failed"
    assert summary["files_invalid"] == 1

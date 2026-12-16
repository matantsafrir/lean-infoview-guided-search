"""Tests for resumable per-file extraction shards."""

import json
from collections import Counter
from pathlib import Path

import infoview_data.shards as shards
from infoview_data.shards import (
    ARTIFACT_NAMES,
    SHARD_PIPELINE_VERSION,
    SHARD_STATUS_SCHEMA_VERSION,
    _artifact_metadata,
    _atomic_write_json,
    _build_one_shard,
    _complete_status_is_valid,
    _sha256_file,
    _shard_directory,
    load_corpus_manifest,
)


def test_fixture_manifest_resolves_an_exact_project_file() -> None:
    manifest = load_corpus_manifest(Path("manifests/proof_forms_fixture.json"))

    assert manifest.name == "proof_forms_fixture"
    assert len(manifest.entries) == 1
    entry = manifest.entries[0]
    assert entry.module == "InfoviewFixtures.ProofForms"
    assert entry.project_file == "lean/InfoviewFixtures/ProofForms.lean"
    assert entry.path.is_file()


def test_elementary_discrete_math_manifest_is_the_frozen_281_file_scope() -> None:
    manifest = load_corpus_manifest(
        Path("manifests/elementary_discrete_math.json")
    )

    assert manifest.name == "elementary_discrete_math"
    assert len(manifest.entries) == 281
    assert Counter(entry.area for entry in manifest.entries) == {
        "logic": 50,
        "set": 44,
        "finset": 43,
        "fintype": 28,
        "finite": 8,
        "bool": 4,
        "nat": 66,
        "int": 22,
        "interval": 16,
    }
    assert manifest.fingerprint == (
        "08e91189be75f1561c804b536952c39bc4c857b934658dd2d96240429ce830ca"
    )


def test_smoke_manifest_samples_every_frozen_scope_area_once() -> None:
    full = load_corpus_manifest(
        Path("manifests/elementary_discrete_math.json")
    )
    smoke = load_corpus_manifest(
        Path("manifests/elementary_discrete_math_smoke.json")
    )

    full_entries = {
        (entry.module, entry.project_file, entry.area) for entry in full.entries
    }
    assert len(smoke.entries) == 9
    assert Counter(entry.area for entry in smoke.entries) == {
        "logic": 1,
        "set": 1,
        "finset": 1,
        "fintype": 1,
        "finite": 1,
        "bool": 1,
        "nat": 1,
        "int": 1,
        "interval": 1,
    }
    assert all(
        (entry.module, entry.project_file, entry.area) in full_entries
        for entry in smoke.entries
    )


def test_completed_shard_is_skipped_only_while_every_checksum_matches(
    tmp_path,
) -> None:
    manifest = load_corpus_manifest(Path("manifests/proof_forms_fixture.json"))
    entry = manifest.entries[0]
    shard = _shard_directory(tmp_path, entry.module)
    shard.mkdir(parents=True)
    for name in ARTIFACT_NAMES:
        (shard / name).write_text("{}\n" if name.endswith(".json") else "")
    source_sha256 = _sha256_file(entry.path)
    environment_sha256 = "test-environment"
    status = {
        "schema_version": SHARD_STATUS_SCHEMA_VERSION,
        "pipeline_version": SHARD_PIPELINE_VERSION,
        "state": "complete",
        "entry": entry.to_dict(),
        "source_sha256": source_sha256,
        "environment_sha256": environment_sha256,
        "selected_declarations": 0,
        "records": 0,
        "artifacts": {
            name: _artifact_metadata(shard / name) for name in ARTIFACT_NAMES
        },
    }
    _atomic_write_json(shard / "status.json", status)

    valid, loaded = _complete_status_is_valid(
        shard, entry, source_sha256, environment_sha256
    )
    assert valid
    assert loaded == status

    (shard / "training.jsonl").write_text(json.dumps({"corrupt": True}) + "\n")
    valid, _ = _complete_status_is_valid(
        shard, entry, source_sha256, environment_sha256
    )
    assert not valid


def test_failed_file_records_a_resumable_failure_status(
    tmp_path, monkeypatch
) -> None:
    manifest = load_corpus_manifest(Path("manifests/proof_forms_fixture.json"))
    entry = manifest.entries[0]

    def fail_context_extraction(*_args, **_kwargs):
        raise ValueError("deliberate extraction failure")

    monkeypatch.setattr(
        shards, "extract_context_commands", fail_context_extraction
    )
    status = _build_one_shard(entry, tmp_path, "test-environment")

    assert status["state"] == "failed"
    assert status["error_type"] == "ValueError"
    assert status["error"] == "deliberate extraction failure"
    stored = json.loads(
        (_shard_directory(tmp_path, entry.module) / "status.json").read_text()
    )
    assert stored == status

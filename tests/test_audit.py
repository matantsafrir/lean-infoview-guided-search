"""Tests for the full positive-corpus quality audit."""

import json
from pathlib import Path

from infoview_data.annotations import derive_annotations
from infoview_data.audit import _distribution, audit_positive_dataset
from infoview_data.schema import SCHEMA_VERSION
from infoview_data.training import to_training_record


def _record(
    *,
    record_id: str,
    prefix: str,
    cursor: dict[str, object],
    lean_output: dict[str, object],
    variant_kind: str,
) -> dict[str, object]:
    return {
        "schema_version": SCHEMA_VERSION,
        "id": record_id,
        "declaration": {
            "id": "declaration-1",
            "name": "InfoviewFixtures.demo",
            "module": "InfoviewFixtures.Basic",
            "kind": "theorem",
            "proof_kind": "simple",
        },
        "variant": {
            "kind": variant_kind,
            "parent_id": "declaration-1",
        },
        "provenance": {
            "source_kind": "library",
            "generation_method": "test",
        },
        "cursor": cursor,
        "input": {
            "context": "import Mathlib\n\nnamespace InfoviewFixtures\n\n",
            "prefix": prefix,
        },
        "lean_output": lean_output,
        "annotations": derive_annotations(lean_output),
    }


def _write_jsonl(path: Path, records: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            json.dump(record, stream, ensure_ascii=False)
            stream.write("\n")


def test_distribution_uses_stable_nearest_rank_percentiles() -> None:
    assert _distribution([]) == {"count": 0}
    assert _distribution([1, 2, 3, 4, 100]) == {
        "count": 5,
        "mean": 22,
        "p0": 1,
        "p25": 2,
        "p50": 3,
        "p75": 4,
        "p90": 100,
        "p95": 100,
        "p99": 100,
        "p100": 100,
    }


def test_positive_audit_checks_exact_training_projection_and_groups(tmp_path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "name": "audit_fixture",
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
    first_prefix = "theorem demo : True := by"
    open_output = {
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
    completed_prefix = first_prefix + "\n  trivial\n"
    complete_output = {"goals": [], "diagnostics": []}
    canonical = [
        _record(
            record_id="record-1",
            prefix=first_prefix,
            cursor={
                "kind": "token",
                "index": 0,
                "token_text": "by",
                "token_start_byte": 0,
                "token_end_byte": 2,
                "declaration_character_offset": len(first_prefix),
            },
            lean_output=open_output,
            variant_kind="base_prefix",
        ),
        _record(
            record_id="record-2",
            prefix=completed_prefix,
            cursor={
                "kind": "completion",
                "index": 1,
                "token_text": None,
                "token_start_byte": None,
                "token_end_byte": None,
                "declaration_character_offset": len(completed_prefix),
            },
            lean_output=complete_output,
            variant_kind="base_completion",
        ),
    ]
    shard = tmp_path / "shards" / "InfoviewFixtures" / "Basic"
    _write_jsonl(shard / "canonical.jsonl", canonical)
    _write_jsonl(
        shard / "training.jsonl",
        [to_training_record(record) for record in canonical],
    )

    json_output = tmp_path / "summary.json"
    report_output = tmp_path / "report.md"
    samples_output = tmp_path / "samples.md"
    summary = audit_positive_dataset(
        manifest,
        tmp_path / "shards",
        json_output,
        report_output,
        samples_output,
    )

    assert summary["quality_gate"]["state"] == "passed"
    assert summary["counts"]["records"] == 2
    assert summary["counts"]["declarations"] == 1
    assert summary["counts"]["cursor_kinds"] == {"completion": 1, "token": 1}
    assert summary["checks"]["canonical_training_projection_mismatches"] == 0
    assert summary["checks"]["ambiguous_model_inputs"] == 0
    assert summary["areas"]["logic"]["declarations"] == 1
    assert summary["sampling"]["sample_count"] == 2
    assert json.loads(json_output.read_text())["quality_gate"]["state"] == "passed"
    assert "Structural quality gate: PASSED" in report_output.read_text()
    assert "theorem demo : True := by" in samples_output.read_text()

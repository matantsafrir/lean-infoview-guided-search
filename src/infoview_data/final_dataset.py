"""Build the annotation-free combined dataset used for model training."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
from typing import Any, TextIO

from infoview_data.extract import PROJECT_ROOT
from infoview_data.reprover_pilot import _read_jsonl
from infoview_data.shards import (
    DEFAULT_SHARD_OUTPUT,
    _atomic_write_json,
    _atomic_write_text,
    _module_parts,
    _sha256_file,
    load_corpus_manifest,
)
from infoview_data.split import DEFAULT_SPLIT_ASSIGNMENTS
from infoview_data.training import render_training_target, to_training_record


FINAL_DATASET_SCHEMA_VERSION = "1.0.0"
DEFAULT_FINAL_DIRECTORY = PROJECT_ROOT / "data" / "processed" / "final"
DEFAULT_FINAL_INDEX_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "final_dataset"
)
DEFAULT_FINAL_SUMMARY = DEFAULT_FINAL_INDEX_DIRECTORY / "summary.json"
DEFAULT_FINAL_EXCLUSIONS = DEFAULT_FINAL_INDEX_DIRECTORY / "exclusions.jsonl"
DEFAULT_FINAL_REPORT = PROJECT_ROOT / "reports" / "final_dataset.md"
DEFAULT_REPROVER_FULL_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "reprover_full"
)
DEFAULT_MAX_POSITIVE_TARGET_CHARACTERS = 10_000
SPLITS = ("train", "validation", "test")


def _jsonl_records(path: Path):
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    lines = [json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records]
    _atomic_write_text(path.expanduser().resolve(), "\n".join(lines) + "\n")


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _distribution(values: list[int]) -> dict[str, float | int]:
    if not values:
        return {"count": 0}
    ordered = sorted(values)

    def percentile(value: int) -> int:
        index = round((len(ordered) - 1) * value / 100)
        return ordered[index]

    return {
        "count": len(ordered),
        "mean": round(sum(ordered) / len(ordered), 3),
        "p0": ordered[0],
        "p50": percentile(50),
        "p90": percentile(90),
        "p95": percentile(95),
        "p99": percentile(99),
        "p100": ordered[-1],
    }


def _load_assignments(path: Path) -> dict[str, dict[str, Any]]:
    assignments = {}
    for record in _read_jsonl(path):
        parent_id = record.get("parent_id")
        split = record.get("split")
        if not isinstance(parent_id, str) or split not in SPLITS:
            raise ValueError("Invalid split assignment")
        if parent_id in assignments:
            raise ValueError(f"Duplicate split assignment for {parent_id}")
        assignments[parent_id] = record
    return assignments


def positive_training_payload(record: dict[str, Any]) -> dict[str, str]:
    """Return the existing whitelisted positive training representation."""
    payload = to_training_record(record)
    if set(payload) != {"input", "target"}:
        raise ValueError("Positive payload contains a non-model field")
    return payload


def reprover_training_payload(
    base_record: dict[str, Any],
    checkpoint: dict[str, Any],
    proposal: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, str]:
    """Reconstruct the normalized code prefix and exact saved Lean response."""
    if proposal["checkpoint_id"] != checkpoint["checkpoint_id"]:
        raise ValueError("Proposal/checkpoint mismatch")
    if result["proposal_id"] != proposal["proposal_id"]:
        raise ValueError("Result/proposal mismatch")
    if base_record["id"] != checkpoint["source_record_id"]:
        raise ValueError("Checkpoint/base-record mismatch")
    if base_record["variant"]["parent_id"] != checkpoint["parent_id"]:
        raise ValueError("Checkpoint parent differs from canonical parent")
    if result.get("system_error") is not None or result.get("lean_output") is None:
        raise ValueError("A system failure cannot become a training example")
    base = positive_training_payload(base_record)
    payload = {
        "input": (
            base["input"]
            + checkpoint["source"]["continuation_separator"]
            + proposal["tactic"]
        ),
        "target": render_training_target(result["lean_output"]),
    }
    if set(payload) != {"input", "target"}:
        raise AssertionError("ReProver payload contains a non-model field")
    return payload


class _OutputWriters:
    def __init__(self, output_dir: Path, index_dir: Path):
        self.output_dir = output_dir.expanduser().resolve()
        self.index_dir = index_dir.expanduser().resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.model_paths = {
            split: self.output_dir / f"{split}.jsonl" for split in SPLITS
        }
        self.index_paths = {
            split: self.index_dir / f"{split}.index.jsonl" for split in SPLITS
        }
        self.temporary_model_paths = {
            split: path.with_suffix(path.suffix + ".tmp")
            for split, path in self.model_paths.items()
        }
        self.temporary_index_paths = {
            split: path.with_suffix(path.suffix + ".tmp")
            for split, path in self.index_paths.items()
        }
        self.model_streams: dict[str, TextIO] = {}
        self.index_streams: dict[str, TextIO] = {}

    def __enter__(self):
        self.model_streams = {
            split: path.open("w", encoding="utf-8")
            for split, path in self.temporary_model_paths.items()
        }
        self.index_streams = {
            split: path.open("w", encoding="utf-8")
            for split, path in self.temporary_index_paths.items()
        }
        return self

    def write(
        self,
        split: str,
        payload: dict[str, str],
        index: dict[str, Any],
    ) -> None:
        if split not in SPLITS:
            raise ValueError(f"Unknown split {split}")
        if set(payload) != {"input", "target"}:
            raise ValueError("Model-facing records may contain only input and target")
        if not all(isinstance(value, str) for value in payload.values()):
            raise ValueError("Model-facing input and target must be strings")
        self.model_streams[split].write(
            json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n"
        )
        self.index_streams[split].write(
            json.dumps(index, ensure_ascii=False, sort_keys=True) + "\n"
        )

    def __exit__(self, error_type, _error, _traceback):
        for stream in (*self.model_streams.values(), *self.index_streams.values()):
            stream.close()
        if error_type is None:
            for split in SPLITS:
                os.replace(self.temporary_model_paths[split], self.model_paths[split])
                os.replace(self.temporary_index_paths[split], self.index_paths[split])
        else:
            for path in (
                *self.temporary_model_paths.values(),
                *self.temporary_index_paths.values(),
            ):
                path.unlink(missing_ok=True)
        return False


class _Audit:
    def __init__(self):
        self.counts = Counter()
        self.split_counts: dict[str, Counter] = defaultdict(Counter)
        self.parents: dict[str, set[str]] = defaultdict(set)
        self.input_lengths: list[int] = []
        self.target_lengths: list[int] = []
        self.input_identity: dict[str, tuple[str, str, str]] = {}
        self.pair_identity = set()
        self.repeated_inputs = 0
        self.duplicate_pairs = 0
        self.conflicting_inputs = 0
        self.cross_split_inputs = 0

    def add(
        self,
        split: str,
        source_kind: str,
        example_id: str,
        parent_id: str,
        payload: dict[str, str],
    ) -> None:
        self.counts["records"] += 1
        self.counts[source_kind] += 1
        self.split_counts[split]["records"] += 1
        self.split_counts[split][source_kind] += 1
        self.parents[split].add(parent_id)
        self.input_lengths.append(len(payload["input"]))
        self.target_lengths.append(len(payload["target"]))

        input_hash = _hash_text(payload["input"])
        target_hash = _hash_text(payload["target"])
        pair_hash = _hash_text(input_hash + "\0" + target_hash)
        previous = self.input_identity.get(input_hash)
        if previous is not None:
            self.repeated_inputs += 1
            previous_target, previous_split, _previous_id = previous
            if previous_target != target_hash:
                self.conflicting_inputs += 1
            if previous_split != split:
                self.cross_split_inputs += 1
        else:
            self.input_identity[input_hash] = (target_hash, split, example_id)
        if pair_hash in self.pair_identity:
            self.duplicate_pairs += 1
        else:
            self.pair_identity.add(pair_hash)


def _verify_attempt_hashes(
    checkpoints: list[dict[str, Any]],
    proposals: list[dict[str, Any]],
    results: list[dict[str, Any]],
) -> None:
    source_cache: dict[str, bytes] = {}
    base_hashes: dict[str, Any] = {}
    checkpoints_by_id = {item["checkpoint_id"]: item for item in checkpoints}
    if len(checkpoints_by_id) != len(checkpoints):
        raise ValueError("Duplicate ReProver checkpoint IDs")
    for checkpoint in checkpoints:
        source_file = checkpoint["source"]["file"]
        source = source_cache.get(source_file)
        if source is None:
            recorded_path = Path(source_file)
            source_path = (
                recorded_path
                if recorded_path.is_file()
                else PROJECT_ROOT / source_file
            )
            if not source_path.is_file() and "/Mathlib/" in source_file:
                mathlib_relative = "Mathlib/" + source_file.split("/Mathlib/", 1)[1]
                source_path = (
                    PROJECT_ROOT
                    / "lean"
                    / ".lake"
                    / "packages"
                    / "mathlib"
                    / mathlib_relative
                )
            source_path = source_path.resolve()
            if not source_path.is_file():
                raise ValueError(f"Cannot find ReProver source: {source_file}")
            source = source_path.read_bytes()
            if hashlib.sha256(source).hexdigest() != checkpoint["source"]["sha256"]:
                raise ValueError(f"ReProver source changed: {source_file}")
            source_cache[source_file] = source
        elif hashlib.sha256(source).hexdigest() != checkpoint["source"]["sha256"]:
            raise ValueError(f"Inconsistent ReProver source hash: {source_file}")
        cursor = checkpoint["cursor"]["file_byte_offset"]
        prefix = source[:cursor]
        if hashlib.sha256(prefix).hexdigest() != checkpoint["source"]["prefix_sha256"]:
            raise ValueError(f"ReProver prefix changed: {checkpoint['checkpoint_id']}")
        base_hashes[checkpoint["checkpoint_id"]] = hashlib.sha256(prefix)

    if len(proposals) != len(results):
        raise ValueError("ReProver proposal/result counts differ")
    for proposal, result in zip(proposals, results, strict=True):
        if proposal["proposal_id"] != result["proposal_id"]:
            raise ValueError("ReProver proposal/result order differs")
        checkpoint = checkpoints_by_id.get(proposal["checkpoint_id"])
        if checkpoint is None:
            raise ValueError("Proposal references an unknown checkpoint")
        digest = base_hashes[checkpoint["checkpoint_id"]].copy()
        digest.update(
            (
                checkpoint["source"]["continuation_separator"]
                + proposal["tactic"]
            ).encode()
        )
        if digest.hexdigest() != result["attempted_source_sha256"]:
            raise ValueError(f"Attempt hash mismatch: {proposal['proposal_id']}")


def _truncate(value: str, limit: int = 1800) -> str:
    if len(value) <= limit:
        return value
    return value[:limit] + "\n… <preview truncated>"


def _render_report(summary: dict[str, Any], samples: dict[str, dict[str, Any]]) -> str:
    lines = [
        "# Final combined dataset",
        "",
        "The model-facing files contain exactly two string fields: `input` and "
        "`target`. All identifiers, split assignments, provenance, and analysis "
        "labels are stored only in separate index files.",
        "",
        "## Counts",
        "",
        f"- Total: **{summary['counts']['records']:,}** examples.",
        f"- Positive: **{summary['counts']['positive']:,}**.",
        f"- ReProver: **{summary['counts']['reprover']:,}**.",
        f"- Long positive exclusions: "
        f"**{summary['exclusions']['reasons'].get('positive_target_too_long', 0):,}**.",
        f"- ReProver inputs already present among positive examples: "
        f"**{summary['exclusions']['reasons'].get('reprover_input_already_positive', 0):,}**.",
        "",
        "| Split | Positive | ReProver | Total |",
        "|---|---:|---:|---:|",
    ]
    for split in SPLITS:
        counts = summary["splits"][split]
        lines.append(
            f"| {split} | {counts.get('positive', 0):,} | "
            f"{counts.get('reprover', 0):,} | {counts['records']:,} |"
        )
    lines.extend(
        [
            "",
            "## Integrity",
            "",
            f"- Quality gate: **{summary['quality_gate']['state']}**.",
            f"- Conflicting repeated inputs: "
            f"**{summary['identity']['conflicting_inputs']:,}**.",
            f"- Inputs repeated across splits: "
            f"**{summary['identity']['cross_split_inputs']:,}**.",
            f"- Parent overlap across splits: "
            f"**{summary['identity']['cross_split_parent_overlap']:,}**.",
            f"- Exact duplicate pairs beyond the first: "
            f"**{summary['identity']['exact_duplicate_pairs_beyond_first']:,}**.",
            "",
            "## Model-facing previews",
        ]
    )
    labels = {
        "positive_unfinished": "Original unfinished proof",
        "positive_complete": "Original completed proof",
        "reprover_success": "Accepted ReProver suggestion",
        "reprover_failure": "Recognized tactic failure",
        "reprover_syntax": "Syntax error",
        "reprover_unknown": "Unknown name or tactic",
    }
    for key, title in labels.items():
        sample = samples.get(key)
        if sample is None:
            continue
        lines.extend(
            [
                "",
                f"### {title}",
                "",
                "Input:",
                "",
                "```lean",
                _truncate(sample["input"]),
                "```",
                "",
                "Target:",
                "",
                "```text",
                _truncate(sample["target"]),
                "```",
            ]
        )
    return "\n".join(lines) + "\n"


def build_final_dataset(
    manifest_file: Path,
    shard_root: Path = DEFAULT_SHARD_OUTPUT,
    assignments_file: Path = DEFAULT_SPLIT_ASSIGNMENTS,
    reprover_directory: Path = DEFAULT_REPROVER_FULL_DIRECTORY,
    output_directory: Path = DEFAULT_FINAL_DIRECTORY,
    index_directory: Path = DEFAULT_FINAL_INDEX_DIRECTORY,
    summary_file: Path = DEFAULT_FINAL_SUMMARY,
    exclusions_file: Path = DEFAULT_FINAL_EXCLUSIONS,
    report_file: Path = DEFAULT_FINAL_REPORT,
    *,
    max_positive_target_characters: int = DEFAULT_MAX_POSITIVE_TARGET_CHARACTERS,
) -> dict[str, Any]:
    """Build split model files and a separate auditable index."""
    if max_positive_target_characters <= 0:
        raise ValueError("Positive target limit must be positive")
    manifest = load_corpus_manifest(manifest_file)
    assignments = _load_assignments(assignments_file)
    checkpoints = _read_jsonl(reprover_directory / "checkpoints.jsonl")
    proposals = _read_jsonl(reprover_directory / "proposals.jsonl")
    results = _read_jsonl(reprover_directory / "results.jsonl")
    checkpoint_by_id = {item["checkpoint_id"]: item for item in checkpoints}
    needed_base_ids = {item["source_record_id"] for item in checkpoints}
    _verify_attempt_hashes(checkpoints, proposals, results)

    audit = _Audit()
    exclusions = []
    base_records: dict[str, dict[str, Any]] = {}
    positive_raw = 0
    samples: dict[str, dict[str, Any]] = {}
    positive_inputs: dict[str, dict[str, str]] = {}
    exclusion_reasons = Counter()

    with _OutputWriters(output_directory, index_directory) as writers:
        root = shard_root.expanduser().resolve()
        for entry in manifest.entries:
            canonical_file = root.joinpath(*_module_parts(entry.module), "canonical.jsonl")
            if not canonical_file.is_file():
                raise ValueError(f"Missing canonical shard for {entry.module}")
            for record in _jsonl_records(canonical_file):
                positive_raw += 1
                parent_id = record["variant"]["parent_id"]
                assignment = assignments.get(parent_id)
                if assignment is None:
                    raise ValueError(f"Positive record has no split: {record['id']}")
                if assignment["module"] != record["declaration"]["module"]:
                    raise ValueError("Positive assignment module mismatch")
                if record["id"] in needed_base_ids:
                    base_records[record["id"]] = record
                payload = positive_training_payload(record)
                target_characters = len(payload["target"])
                if target_characters >= max_positive_target_characters:
                    exclusion_reasons["positive_target_too_long"] += 1
                    exclusions.append(
                        {
                            "schema_version": FINAL_DATASET_SCHEMA_VERSION,
                            "example_id": f"positive:{record['id']}",
                            "source_id": record["id"],
                            "parent_id": parent_id,
                            "split": assignment["split"],
                            "module": record["declaration"]["module"],
                            "declaration": record["declaration"]["name"],
                            "cursor_index": record["cursor"]["index"],
                            "target_characters": target_characters,
                            "reason": "positive_target_too_long",
                            "limit_characters": max_positive_target_characters,
                        }
                    )
                    continue
                split = assignment["split"]
                example_id = f"positive:{record['id']}"
                index = {
                    "schema_version": FINAL_DATASET_SCHEMA_VERSION,
                    "example_id": example_id,
                    "source_kind": "positive",
                    "source_id": record["id"],
                    "parent_id": parent_id,
                    "split": split,
                }
                writers.write(split, payload, index)
                audit.add(split, "positive", example_id, parent_id, payload)
                input_hash = _hash_text(payload["input"])
                if input_hash in positive_inputs:
                    raise ValueError("Positive dataset contains a repeated input")
                positive_inputs[input_hash] = {
                    "example_id": example_id,
                    "parent_id": parent_id,
                    "split": split,
                    "target_hash": _hash_text(payload["target"]),
                }
                if "positive_unfinished" not in samples and record["lean_output"]["goals"]:
                    samples["positive_unfinished"] = payload
                if (
                    "positive_complete" not in samples
                    and record["cursor"]["kind"] == "completion"
                ):
                    samples["positive_complete"] = payload

        if set(base_records) != needed_base_ids:
            missing = sorted(needed_base_ids - set(base_records))
            raise ValueError(f"Missing ReProver base records: {missing[:5]}")

        for proposal, result in zip(proposals, results, strict=True):
            checkpoint = checkpoint_by_id.get(proposal["checkpoint_id"])
            if checkpoint is None:
                raise ValueError("ReProver proposal has no checkpoint")
            parent_id = checkpoint["parent_id"]
            assignment = assignments.get(parent_id)
            if assignment is None or assignment["split"] != checkpoint["split"]:
                raise ValueError("ReProver split differs from parent split")
            base_record = base_records[checkpoint["source_record_id"]]
            payload = reprover_training_payload(
                base_record, checkpoint, proposal, result
            )
            split = checkpoint["split"]
            example_id = f"reprover:{proposal['proposal_id']}"
            existing_positive = positive_inputs.get(_hash_text(payload["input"]))
            if existing_positive is not None:
                if (
                    existing_positive["parent_id"] != parent_id
                    or existing_positive["split"] != split
                ):
                    raise ValueError(
                        "A ReProver input duplicates a positive input from a "
                        "different parent or split"
                    )
                exclusion_reasons["reprover_input_already_positive"] += 1
                exclusions.append(
                    {
                        "schema_version": FINAL_DATASET_SCHEMA_VERSION,
                        "example_id": example_id,
                        "source_id": proposal["proposal_id"],
                        "checkpoint_id": checkpoint["checkpoint_id"],
                        "parent_id": parent_id,
                        "split": split,
                        "analysis_category": result["analysis"]["category"],
                        "existing_positive_example_id": existing_positive[
                            "example_id"
                        ],
                        "target_identical": (
                            existing_positive["target_hash"]
                            == _hash_text(payload["target"])
                        ),
                        "reason": "reprover_input_already_positive",
                    }
                )
                continue
            index = {
                "schema_version": FINAL_DATASET_SCHEMA_VERSION,
                "example_id": example_id,
                "source_kind": "reprover",
                "source_id": proposal["proposal_id"],
                "checkpoint_id": checkpoint["checkpoint_id"],
                "parent_id": parent_id,
                "split": split,
                "analysis_category": result["analysis"]["category"],
            }
            writers.write(split, payload, index)
            audit.add(split, "reprover", example_id, parent_id, payload)
            category = result["analysis"]["category"]
            if (
                "reprover_success" not in samples
                and category in {"accepted_closed_goal", "accepted_with_open_goals"}
            ):
                samples["reprover_success"] = payload
            elif "reprover_failure" not in samples and category == "recognized_tactic_failure":
                samples["reprover_failure"] = payload
            elif "reprover_syntax" not in samples and category == "invalid_syntax":
                samples["reprover_syntax"] = payload
            elif "reprover_unknown" not in samples and category == "unknown_name_or_tactic":
                samples["reprover_unknown"] = payload

    _write_jsonl(exclusions_file, exclusions)
    parent_overlap = sum(
        len(audit.parents[left] & audit.parents[right])
        for index, left in enumerate(SPLITS)
        for right in SPLITS[index + 1 :]
    )
    positive_exclusion_count = exclusion_reasons["positive_target_too_long"]
    reprover_exclusion_count = exclusion_reasons[
        "reprover_input_already_positive"
    ]
    expected_positive = positive_raw - positive_exclusion_count
    expected_reprover = len(results) - reprover_exclusion_count
    expected_total = expected_positive + expected_reprover
    blocking = []
    if audit.counts["positive"] != expected_positive:
        blocking.append("positive_count_mismatch")
    if audit.counts["reprover"] != expected_reprover:
        blocking.append("reprover_count_mismatch")
    if audit.counts["records"] != expected_total:
        blocking.append("total_count_mismatch")
    if audit.conflicting_inputs:
        blocking.append("conflicting_repeated_inputs")
    if audit.cross_split_inputs:
        blocking.append("input_overlap_across_splits")
    if parent_overlap:
        blocking.append("parent_overlap_across_splits")

    summary = {
        "schema_version": FINAL_DATASET_SCHEMA_VERSION,
        "state": "complete" if not blocking else "failed",
        "model_facing_fields": ["input", "target"],
        "counts": dict(audit.counts),
        "source": {
            "positive_raw": positive_raw,
            "reprover_raw": len(results),
        },
        "exclusions": {
            "count": len(exclusions),
            "reasons": dict(sorted(exclusion_reasons.items())),
            "positive_target_character_limit": max_positive_target_characters,
            "file": str(exclusions_file),
        },
        "splits": {
            split: {
                **dict(audit.split_counts[split]),
                "parents": len(audit.parents[split]),
            }
            for split in SPLITS
        },
        "lengths_characters": {
            "input": _distribution(audit.input_lengths),
            "target": _distribution(audit.target_lengths),
        },
        "identity": {
            "unique_inputs": len(audit.input_identity),
            "repeated_input_records_beyond_first": audit.repeated_inputs,
            "conflicting_inputs": audit.conflicting_inputs,
            "exact_duplicate_pairs_beyond_first": audit.duplicate_pairs,
            "cross_split_inputs": audit.cross_split_inputs,
            "cross_split_parent_overlap": parent_overlap,
        },
        "quality_gate": {
            "state": "passed" if not blocking else "failed",
            "blocking_issues": blocking,
        },
        "artifacts": {
            split: {
                "model_file": str(output_directory / f"{split}.jsonl"),
                "model_sha256": _sha256_file(output_directory / f"{split}.jsonl"),
                "index_file": str(index_directory / f"{split}.index.jsonl"),
                "index_sha256": _sha256_file(
                    index_directory / f"{split}.index.jsonl"
                ),
            }
            for split in SPLITS
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(summary, samples))
    if blocking:
        raise ValueError(f"Final dataset quality gate failed: {blocking}")
    return summary

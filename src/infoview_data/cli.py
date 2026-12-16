"""Command-line entry point for the dataset pipeline."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from infoview_data import __version__
from infoview_data.audit import (
    DEFAULT_AUDIT_JSON,
    DEFAULT_AUDIT_REPORT,
    DEFAULT_AUDIT_SAMPLES,
    audit_positive_dataset,
)
from infoview_data.baseline import (
    DEFAULT_BASELINE_BATCH_SIZE,
    DEFAULT_BASELINE_COUNT,
    DEFAULT_BASELINE_PURPOSE,
    DEFAULT_BASELINE_PREDICTIONS,
    DEFAULT_BASELINE_REPORT,
    DEFAULT_BASELINE_SAMPLE,
    DEFAULT_BASELINE_SAMPLE_SUMMARY,
    DEFAULT_BASELINE_SEED,
    DEFAULT_BASELINE_SUMMARY,
    DEFAULT_BASELINE_TITLE,
    DEFAULT_MAX_NEW_TOKENS,
    evaluate_baseline_predictions,
    generate_baseline_predictions,
    prepare_baseline_sample,
)
from infoview_data.context import DEFAULT_CONTEXT_OUTPUT, extract_context_pilot
from infoview_data.cursorize import (
    DEFAULT_FIXTURE_RECORDS,
    DEFAULT_FIXTURE_TRACES,
    build_base_prefix_records,
)
from infoview_data.extract import DEFAULT_FIXTURE_OUTPUT, extract_fixtures
from infoview_data.final_dataset import (
    DEFAULT_FINAL_DIRECTORY,
    DEFAULT_FINAL_EXCLUSIONS,
    DEFAULT_FINAL_INDEX_DIRECTORY,
    DEFAULT_FINAL_REPORT,
    DEFAULT_FINAL_SUMMARY,
    DEFAULT_MAX_POSITIVE_TARGET_CHARACTERS,
    DEFAULT_REPROVER_FULL_DIRECTORY,
    build_final_dataset,
)
from infoview_data.goal_length_audit import (
    DEFAULT_GOAL_LENGTH_RECORDS,
    DEFAULT_GOAL_LENGTH_REPORT,
    DEFAULT_GOAL_LENGTH_SUMMARY,
    audit_active_goal_length,
)
from infoview_data.goal_count_probe import (
    DEFAULT_GOAL_COUNT_PROBE_COMPARISON,
    DEFAULT_GOAL_COUNT_PROBE_OUTPUT,
    DEFAULT_GOAL_COUNT_PROBE_REPORT,
    DEFAULT_GOAL_COUNT_PROBE_RESULTS_REPORT,
    DEFAULT_GOAL_COUNT_PROBE_ROOT,
    DEFAULT_GOAL_COUNT_PROBE_SEED,
    DEFAULT_GOAL_COUNT_PROBE_SUMMARY,
    compare_goal_count_probes,
    prepare_goal_count_probe,
    train_goal_count_probe_layer,
)
from infoview_data.goal_count_analysis import (
    DEFAULT_GOAL_COUNT_ANALYSIS,
    DEFAULT_GOAL_COUNT_ANALYSIS_CSV,
    DEFAULT_GOAL_COUNT_ANALYSIS_PLOT,
    DEFAULT_GOAL_COUNT_ANALYSIS_REPORT,
    DEFAULT_GOAL_COUNT_TEST_MANIFEST,
    analyze_goal_count_probe_full,
)
from infoview_data.inventory import (
    DEFAULT_INVENTORY_JSON,
    DEFAULT_INVENTORY_REPORT,
    DEFAULT_MANIFEST_INVENTORY_JSON,
    DEFAULT_MANIFEST_INVENTORY_REPORT,
    build_corpus_inventory,
    build_manifest_inventory,
)
from infoview_data.heldout_evaluation import (
    DEFAULT_HELDOUT_PARTS,
    DEFAULT_HELDOUT_PREDICTIONS,
    DEFAULT_HELDOUT_PREDICTION_PARTS,
    DEFAULT_HELDOUT_PREPARATION,
    DEFAULT_HELDOUT_REPORT,
    DEFAULT_HELDOUT_SAMPLE,
    DEFAULT_HELDOUT_SHARDS,
    DEFAULT_HELDOUT_SUMMARY,
    merge_heldout_predictions,
    prepare_heldout_evaluation,
)
from infoview_data.mathlib_pilot import (
    DEFAULT_MATHLIB_PILOT_RECORDS,
    DEFAULT_MATHLIB_PILOT_TRAINING,
    build_mathlib_pilot,
)
from infoview_data.mathlib_stage2 import (
    DEFAULT_STAGE2_RECORDS,
    DEFAULT_STAGE2_SUMMARY,
    DEFAULT_STAGE2_TRAINING,
    build_mathlib_stage2,
    verify_stage2_reference,
)
from infoview_data.parallel import write_manifest_parts
from infoview_data.prediction_audit import audit_predictions
from infoview_data.probe_labels import (
    DEFAULT_PROBE_LABEL_DIRECTORY,
    DEFAULT_PROBE_LABEL_REPORT,
    DEFAULT_PROBE_LABEL_SUMMARY,
    prepare_active_goal_probe_labels,
)
from infoview_data.probe_analysis import (
    DEFAULT_FULL_PROBE_ANALYSIS,
    DEFAULT_FULL_PROBE_ANALYSIS_CSV,
    DEFAULT_FULL_PROBE_ANALYSIS_PLOT,
    DEFAULT_FULL_PROBE_ANALYSIS_REPORT,
    DEFAULT_FULL_TEST_MANIFEST,
    DEFAULT_PROBE_BOOTSTRAP_REPETITIONS,
    DEFAULT_PROBE_BOOTSTRAP_SEED,
    analyze_active_goal_probe_full,
)
from infoview_data.probe_activations import (
    DEFAULT_FULL_ACTIVATION_REPORT,
    DEFAULT_FULL_ACTIVATION_ROOT,
    DEFAULT_FULL_ACTIVATION_VALIDATION,
    DEFAULT_PILOT_ACTIVATION_REPORT,
    DEFAULT_PILOT_ACTIVATION_ROOT,
    DEFAULT_PILOT_ACTIVATION_VALIDATION,
    extract_active_goal_probe_activations,
    validate_active_goal_probe_full_activations,
    validate_active_goal_probe_pilot_activations,
)
from infoview_data.probe_classifiers import (
    DEFAULT_FULL_PROBE_COMPARISON,
    DEFAULT_FULL_PROBE_REPORT,
    DEFAULT_FULL_PROBE_ROOT,
    DEFAULT_MATCHED_TEST_MANIFEST,
    DEFAULT_PILOT_PROBE_COMPARISON,
    DEFAULT_PILOT_PROBE_REPORT,
    DEFAULT_PILOT_PROBE_ROOT,
    DEFAULT_PROBE_CLASSIFIER_SEED,
    DEFAULT_PROBE_LAYERS,
    DEFAULT_RANDOM_CONTROL_REPEATS,
    DEFAULT_REGULARIZATION_GRID,
    compare_active_goal_probe_full,
    compare_active_goal_probe_pilot,
    train_active_goal_probe_full_layer,
    train_active_goal_probe_pilot,
)
from infoview_data.probe_plan import (
    DEFAULT_PROBE_FOLDS,
    DEFAULT_PROBE_PILOT_PER_SPLIT,
    DEFAULT_PROBE_PLAN_DIRECTORY,
    DEFAULT_PROBE_PLAN_REPORT,
    DEFAULT_PROBE_PLAN_SEED,
    DEFAULT_PROBE_PLAN_SUMMARY,
    prepare_active_goal_probe_plan,
)
from infoview_data.report import (
    DEFAULT_WALKTHROUGH_OUTPUT,
    DEFAULT_WALKTHROUGH_THEOREM,
    build_theorem_walkthrough,
)
from infoview_data.reprover_pilot import (
    DEFAULT_REPROVER_CHECKPOINTS,
    DEFAULT_REPROVER_MODEL,
    DEFAULT_REPROVER_PROPOSALS,
    DEFAULT_REPROVER_REPORT,
    DEFAULT_REPROVER_RESULTS,
    DEFAULT_REPROVER_REVISION,
    DEFAULT_REPROVER_SEED,
    DEFAULT_REPROVER_SUMMARY,
    evaluate_reprover_proposals,
    generate_reprover_proposals,
    prepare_reprover_checkpoints,
)
from infoview_data.reprover_scale import (
    combine_reprover_runs,
    merge_reprover_evaluation,
    partition_reprover_evaluation,
)
from infoview_data.shards import (
    DEFAULT_SHARD_OUTPUT,
    build_mathlib_shards,
    validate_mathlib_shards,
)
from infoview_data.split import (
    DEFAULT_SPLIT_ASSIGNMENTS,
    DEFAULT_SPLIT_REPORT,
    DEFAULT_SPLIT_SEED,
    DEFAULT_SPLIT_SUMMARY,
    split_positive_dataset,
)
from infoview_data.sft import (
    DEFAULT_SFT_COUNT,
    DEFAULT_SFT_INDEX,
    DEFAULT_SFT_MAX_SEQUENCE_LENGTH,
    DEFAULT_SFT_SAMPLE,
    DEFAULT_SFT_SAMPLE_SUMMARY,
    DEFAULT_SFT_SEED,
    DEFAULT_STRESS_COUNT,
    DEFAULT_STRESS_INDEX,
    DEFAULT_STRESS_SAMPLE,
    DEFAULT_STRESS_SUMMARY,
    prepare_sft_sample,
    prepare_sft_stress_sample,
)
from infoview_data.training import (
    DEFAULT_FIXTURE_TRAINING,
    build_training_records,
)
from infoview_data.token_audit import (
    DEFAULT_FINAL_DATASET,
    DEFAULT_FINAL_INDEX,
    DEFAULT_TOKEN_AUDIT_REPORT,
    DEFAULT_TOKEN_AUDIT_SUMMARY,
    DEFAULT_TOKENIZER_MODEL,
    audit_tokenization,
)
from infoview_data.transition_audit import (
    DEFAULT_TRANSITION_AUDIT_RECORDS,
    DEFAULT_TRANSITION_AUDIT_REPORT,
    DEFAULT_TRANSITION_AUDIT_SAMPLES,
    DEFAULT_TRANSITION_AUDIT_SUMMARY,
    DEFAULT_TRANSITION_SOURCE,
    audit_reprover_transitions,
)
from infoview_data.transition_pilot import (
    DEFAULT_TRANSITION_PILOT_CHECKPOINTS,
    DEFAULT_TRANSITION_PILOT_COMBINATION,
    DEFAULT_TRANSITION_PILOT_DIRECTORY,
    DEFAULT_TRANSITION_PILOT_PROPOSALS,
    DEFAULT_TRANSITION_PILOT_REPORT,
    DEFAULT_TRANSITION_PILOT_RESULTS,
    DEFAULT_TRANSITION_PILOT_SUMMARY,
    combine_reprover_transition_proposals,
    evaluate_reprover_transitions,
    merge_reprover_transition_evaluation,
    prepare_reprover_transition_pilot,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level command-line parser."""
    parser = argparse.ArgumentParser(
        prog="infoview-data",
        description="Build datasets of Lean code prefixes and Infoview states.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command")
    extract_parser = subparsers.add_parser(
        "extract-fixtures",
        help="extract raw proof-state traces from the local Lean fixtures",
    )
    extract_parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_FIXTURE_OUTPUT,
        help=f"output directory (default: {DEFAULT_FIXTURE_OUTPUT})",
    )
    records_parser = subparsers.add_parser(
        "build-fixture-prefixes",
        help="build genuine EOF-prefix records after every proof token",
    )
    records_parser.add_argument(
        "--traces",
        type=Path,
        default=DEFAULT_FIXTURE_TRACES,
        help=f"raw proof-state JSONL (default: {DEFAULT_FIXTURE_TRACES})",
    )
    records_parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_FIXTURE_RECORDS,
        help=f"output JSONL (default: {DEFAULT_FIXTURE_RECORDS})",
    )
    records_parser.add_argument(
        "--engine",
        choices=("incremental", "reference"),
        default="incremental",
        help="Lean querying engine (default: incremental)",
    )
    training_parser = subparsers.add_parser(
        "build-fixture-training",
        help="export annotation-free model-facing training records",
    )
    training_parser.add_argument(
        "--canonical",
        type=Path,
        default=DEFAULT_FIXTURE_RECORDS,
        help=f"canonical prefix JSONL (default: {DEFAULT_FIXTURE_RECORDS})",
    )
    training_parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_FIXTURE_TRAINING,
        help=f"training JSONL (default: {DEFAULT_FIXTURE_TRAINING})",
    )
    context_parser = subparsers.add_parser(
        "extract-context-pilot",
        help="extract shared contexts from representative Mathlib modules",
    )
    context_parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_CONTEXT_OUTPUT,
        help=f"output directory (default: {DEFAULT_CONTEXT_OUTPUT})",
    )
    mathlib_parser = subparsers.add_parser(
        "build-mathlib-pilot",
        help="build contextual Infoview-prefix records for ten Mathlib theorems",
    )
    mathlib_parser.add_argument(
        "--canonical",
        type=Path,
        default=DEFAULT_MATHLIB_PILOT_RECORDS,
        help=f"canonical JSONL (default: {DEFAULT_MATHLIB_PILOT_RECORDS})",
    )
    mathlib_parser.add_argument(
        "--training",
        type=Path,
        default=DEFAULT_MATHLIB_PILOT_TRAINING,
        help=f"training JSONL (default: {DEFAULT_MATHLIB_PILOT_TRAINING})",
    )
    mathlib_parser.add_argument(
        "--contexts",
        type=Path,
        default=DEFAULT_CONTEXT_OUTPUT,
        help=f"context directory (default: {DEFAULT_CONTEXT_OUTPUT})",
    )
    report_parser = subparsers.add_parser(
        "build-mathlib-pilot-report",
        help="render all prefix samples for one pilot theorem as Markdown",
    )
    report_parser.add_argument(
        "--canonical",
        type=Path,
        default=DEFAULT_MATHLIB_PILOT_RECORDS,
        help=f"canonical JSONL (default: {DEFAULT_MATHLIB_PILOT_RECORDS})",
    )
    report_parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_WALKTHROUGH_OUTPUT,
        help=f"Markdown output (default: {DEFAULT_WALKTHROUGH_OUTPUT})",
    )
    report_parser.add_argument(
        "--theorem",
        default=DEFAULT_WALKTHROUGH_THEOREM,
        help=f"theorem name (default: {DEFAULT_WALKTHROUGH_THEOREM})",
    )
    stage2_parser = subparsers.add_parser(
        "build-mathlib-stage2",
        help="collect every theorem proof in the two pilot Mathlib modules",
    )
    stage2_parser.add_argument(
        "--canonical",
        type=Path,
        default=DEFAULT_STAGE2_RECORDS,
        help=f"canonical JSONL (default: {DEFAULT_STAGE2_RECORDS})",
    )
    stage2_parser.add_argument(
        "--training",
        type=Path,
        default=DEFAULT_STAGE2_TRAINING,
        help=f"training JSONL (default: {DEFAULT_STAGE2_TRAINING})",
    )
    stage2_parser.add_argument(
        "--summary",
        type=Path,
        default=DEFAULT_STAGE2_SUMMARY,
        help=f"summary JSON (default: {DEFAULT_STAGE2_SUMMARY})",
    )
    stage2_parser.add_argument(
        "--contexts",
        type=Path,
        default=DEFAULT_CONTEXT_OUTPUT,
        help=f"context directory (default: {DEFAULT_CONTEXT_OUTPUT})",
    )
    verify_stage2_parser = subparsers.add_parser(
        "verify-mathlib-stage2-reference",
        help="cross-check representative Stage 2 states with the reference engine",
    )
    verify_stage2_parser.add_argument(
        "--canonical",
        type=Path,
        default=DEFAULT_STAGE2_RECORDS,
        help=f"canonical JSONL (default: {DEFAULT_STAGE2_RECORDS})",
    )
    verify_stage2_parser.add_argument(
        "--contexts",
        type=Path,
        default=DEFAULT_CONTEXT_OUTPUT,
        help=f"context directory (default: {DEFAULT_CONTEXT_OUTPUT})",
    )
    inventory_parser = subparsers.add_parser(
        "build-corpus-inventory",
        help="inventory the proposed full Mathlib logic-and-set corpus",
    )
    inventory_parser.add_argument(
        "--json",
        type=Path,
        default=DEFAULT_INVENTORY_JSON,
        help=f"machine-readable output (default: {DEFAULT_INVENTORY_JSON})",
    )
    inventory_parser.add_argument(
        "--report",
        type=Path,
        default=DEFAULT_INVENTORY_REPORT,
        help=f"Markdown report (default: {DEFAULT_INVENTORY_REPORT})",
    )
    manifest_inventory_parser = subparsers.add_parser(
        "inventory-mathlib-manifest",
        help="inventory every exact file in a Mathlib extraction manifest",
    )
    manifest_inventory_parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="exact JSON file manifest to inventory",
    )
    manifest_inventory_parser.add_argument(
        "--json",
        type=Path,
        default=DEFAULT_MANIFEST_INVENTORY_JSON,
        help=f"machine-readable output (default: {DEFAULT_MANIFEST_INVENTORY_JSON})",
    )
    manifest_inventory_parser.add_argument(
        "--report",
        type=Path,
        default=DEFAULT_MANIFEST_INVENTORY_REPORT,
        help=f"Markdown report (default: {DEFAULT_MANIFEST_INVENTORY_REPORT})",
    )
    shards_parser = subparsers.add_parser(
        "build-mathlib-shards",
        help="build or resume validated per-file Mathlib extraction shards",
    )
    shards_parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="exact JSON file manifest to extract",
    )
    shards_parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_SHARD_OUTPUT,
        help=f"shard output root (default: {DEFAULT_SHARD_OUTPUT})",
    )
    shards_parser.add_argument(
        "--force",
        action="store_true",
        help="rebuild even when a completed shard passes checksum validation",
    )
    shards_parser.add_argument(
        "--run-summary",
        type=Path,
        help="optional nondefault run-summary path for parallel jobs",
    )
    partition_parser = subparsers.add_parser(
        "partition-mathlib-manifest",
        help="write deterministic balanced child manifests for parallel jobs",
    )
    partition_parser.add_argument("--manifest", type=Path, required=True)
    partition_parser.add_argument("--inventory", type=Path, required=True)
    partition_parser.add_argument("--output", type=Path, required=True)
    partition_parser.add_argument("--parts", type=int, default=16)
    partition_parser.add_argument(
        "--per-file-overhead", type=int, default=200
    )
    validate_shards_parser = subparsers.add_parser(
        "validate-mathlib-shards",
        help="validate exact full-corpus shard coverage and checksums",
    )
    validate_shards_parser.add_argument("--manifest", type=Path, required=True)
    validate_shards_parser.add_argument("--inventory", type=Path, required=True)
    validate_shards_parser.add_argument(
        "--output", type=Path, default=DEFAULT_SHARD_OUTPUT
    )
    validate_shards_parser.add_argument("--summary", type=Path)
    audit_parser = subparsers.add_parser(
        "audit-positive-dataset",
        help="audit balance, integrity, duplication, and lengths in positive shards",
    )
    audit_parser.add_argument("--manifest", type=Path, required=True)
    audit_parser.add_argument(
        "--input", type=Path, default=DEFAULT_SHARD_OUTPUT
    )
    audit_parser.add_argument(
        "--json", type=Path, default=DEFAULT_AUDIT_JSON
    )
    audit_parser.add_argument(
        "--report", type=Path, default=DEFAULT_AUDIT_REPORT
    )
    audit_parser.add_argument(
        "--samples", type=Path, default=DEFAULT_AUDIT_SAMPLES
    )
    split_parser = subparsers.add_parser(
        "split-positive-dataset",
        help="assign parent proofs reproducibly to train, validation, and test",
    )
    split_parser.add_argument("--manifest", type=Path, required=True)
    split_parser.add_argument(
        "--input", type=Path, default=DEFAULT_SHARD_OUTPUT
    )
    split_parser.add_argument(
        "--assignments", type=Path, default=DEFAULT_SPLIT_ASSIGNMENTS
    )
    split_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_SPLIT_SUMMARY
    )
    split_parser.add_argument(
        "--report", type=Path, default=DEFAULT_SPLIT_REPORT
    )
    split_parser.add_argument("--seed", default=DEFAULT_SPLIT_SEED)
    reprover_prepare_parser = subparsers.add_parser(
        "prepare-reprover-pilot",
        help="select reproducible current-Mathlib proof states for ReProver",
    )
    reprover_prepare_parser.add_argument("--manifest", type=Path, required=True)
    reprover_prepare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_SHARD_OUTPUT
    )
    reprover_prepare_parser.add_argument(
        "--assignments", type=Path, default=DEFAULT_SPLIT_ASSIGNMENTS
    )
    reprover_prepare_parser.add_argument(
        "--output", type=Path, default=DEFAULT_REPROVER_CHECKPOINTS
    )
    reprover_count_group = reprover_prepare_parser.add_mutually_exclusive_group()
    reprover_count_group.add_argument("--count", type=int, default=100)
    reprover_count_group.add_argument(
        "--all-eligible",
        action="store_true",
        help="select one checkpoint from every eligible parent proof",
    )
    reprover_prepare_parser.add_argument("--seed", default=DEFAULT_REPROVER_SEED)
    reprover_prepare_parser.add_argument(
        "--max-state-characters", type=int, default=4000
    )
    reprover_prepare_parser.add_argument(
        "--max-state-utf8-bytes",
        type=int,
        default=2299,
        help="maximum UTF-8 bytes before ReProver's end token",
    )
    reprover_prepare_parser.add_argument(
        "--splits",
        nargs="+",
        choices=("train", "validation", "test"),
        default=("train",),
    )
    reprover_prepare_parser.add_argument(
        "--required-checkpoints",
        type=Path,
        help="preserve these existing checkpoints in the selection",
    )
    reprover_prepare_parser.add_argument(
        "--additional-output",
        type=Path,
        help="also write only newly selected checkpoints here",
    )
    reprover_prepare_parser.add_argument(
        "--max-per-parent",
        type=int,
        help="select at most this many fixed-seed random locations per proof",
    )
    reprover_prepare_parser.add_argument(
        "--allow-inline",
        action="store_true",
        help="allow locations not followed by an original line break",
    )
    reprover_generate_parser = subparsers.add_parser(
        "generate-reprover-pilot",
        help="generate ranked tactics for the frozen ReProver checkpoints",
    )
    reprover_generate_parser.add_argument(
        "--checkpoints", type=Path, default=DEFAULT_REPROVER_CHECKPOINTS
    )
    reprover_generate_parser.add_argument(
        "--output", type=Path, default=DEFAULT_REPROVER_PROPOSALS
    )
    reprover_generate_parser.add_argument("--model", default=DEFAULT_REPROVER_MODEL)
    reprover_generate_parser.add_argument(
        "--revision", default=DEFAULT_REPROVER_REVISION
    )
    reprover_generate_parser.add_argument("--candidates", type=int, default=5)
    reprover_generate_parser.add_argument("--batch-size", type=int, default=4)
    reprover_generate_parser.add_argument(
        "--device", choices=("auto", "cpu", "cuda", "mps"), default="auto"
    )
    reprover_generate_parser.add_argument("--max-input-tokens", type=int, default=2300)
    reprover_generate_parser.add_argument("--max-new-tokens", type=int, default=128)
    reprover_generate_parser.add_argument(
        "--generation-method", choices=("beam", "sample"), default="beam"
    )
    reprover_generate_parser.add_argument("--temperature", type=float, default=1.0)
    reprover_generate_parser.add_argument("--top-p", type=float, default=0.95)
    reprover_generate_parser.add_argument("--generation-seed", type=int, default=0)
    reprover_generate_parser.add_argument("--proposal-namespace")
    reprover_evaluate_parser = subparsers.add_parser(
        "evaluate-reprover-pilot",
        help="check ReProver tactics in current Lean and render the analysis",
    )
    reprover_evaluate_parser.add_argument(
        "--checkpoints", type=Path, default=DEFAULT_REPROVER_CHECKPOINTS
    )
    reprover_evaluate_parser.add_argument(
        "--proposals", type=Path, default=DEFAULT_REPROVER_PROPOSALS
    )
    reprover_evaluate_parser.add_argument(
        "--results", type=Path, default=DEFAULT_REPROVER_RESULTS
    )
    reprover_evaluate_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_REPROVER_SUMMARY
    )
    reprover_evaluate_parser.add_argument(
        "--report", type=Path, default=DEFAULT_REPROVER_REPORT
    )
    reprover_evaluate_parser.add_argument("--lean-batch-size", type=int, default=20)
    reprover_partition_parser = subparsers.add_parser(
        "partition-reprover-evaluation",
        help="group ReProver proposals by source file for parallel Lean checking",
    )
    reprover_partition_parser.add_argument("--checkpoints", type=Path, required=True)
    reprover_partition_parser.add_argument("--proposals", type=Path, required=True)
    reprover_partition_parser.add_argument("--output", type=Path, required=True)
    reprover_partition_parser.add_argument("--parts", type=int, default=16)
    reprover_partition_parser.add_argument("--lean-batch-size", type=int, default=50)
    reprover_partition_parser.add_argument(
        "--per-batch-overhead", type=int, default=200
    )
    reprover_merge_parser = subparsers.add_parser(
        "merge-reprover-evaluation",
        help="validate and merge parallel ReProver Lean-checking results",
    )
    reprover_merge_parser.add_argument("--checkpoints", type=Path, required=True)
    reprover_merge_parser.add_argument("--proposals", type=Path, required=True)
    reprover_merge_parser.add_argument("--parts", type=Path, required=True)
    reprover_merge_parser.add_argument("--results", type=Path, required=True)
    reprover_merge_parser.add_argument("--summary", type=Path, required=True)
    reprover_merge_parser.add_argument("--report", type=Path, required=True)
    reprover_combine_parser = subparsers.add_parser(
        "combine-reprover-runs",
        help="combine complete disjoint ReProver runs",
    )
    reprover_combine_parser.add_argument("--checkpoints", type=Path, required=True)
    reprover_combine_parser.add_argument(
        "--run-dir", type=Path, action="append", required=True
    )
    reprover_combine_parser.add_argument("--proposals", type=Path, required=True)
    reprover_combine_parser.add_argument("--results", type=Path, required=True)
    reprover_combine_parser.add_argument("--summary", type=Path, required=True)
    reprover_combine_parser.add_argument("--report", type=Path, required=True)
    final_parser = subparsers.add_parser(
        "build-final-dataset",
        help="combine positive and ReProver examples into split model files",
    )
    final_parser.add_argument("--manifest", type=Path, required=True)
    final_parser.add_argument("--input", type=Path, default=DEFAULT_SHARD_OUTPUT)
    final_parser.add_argument(
        "--assignments", type=Path, default=DEFAULT_SPLIT_ASSIGNMENTS
    )
    final_parser.add_argument(
        "--reprover", type=Path, default=DEFAULT_REPROVER_FULL_DIRECTORY
    )
    final_parser.add_argument("--output", type=Path, default=DEFAULT_FINAL_DIRECTORY)
    final_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX_DIRECTORY
    )
    final_parser.add_argument("--summary", type=Path, default=DEFAULT_FINAL_SUMMARY)
    final_parser.add_argument(
        "--exclusions", type=Path, default=DEFAULT_FINAL_EXCLUSIONS
    )
    final_parser.add_argument("--report", type=Path, default=DEFAULT_FINAL_REPORT)
    final_parser.add_argument(
        "--max-positive-target-characters",
        type=int,
        default=DEFAULT_MAX_POSITIVE_TARGET_CHARACTERS,
    )
    token_parser = subparsers.add_parser(
        "audit-tokenization",
        help="measure final-dataset lengths with a model tokenizer",
    )
    token_parser.add_argument("--model", default=DEFAULT_TOKENIZER_MODEL)
    token_parser.add_argument("--input", type=Path, default=DEFAULT_FINAL_DATASET)
    token_parser.add_argument("--index", type=Path, default=DEFAULT_FINAL_INDEX)
    token_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_TOKEN_AUDIT_SUMMARY
    )
    token_parser.add_argument(
        "--report", type=Path, default=DEFAULT_TOKEN_AUDIT_REPORT
    )
    token_parser.add_argument("--batch-size", type=int, default=512)
    goal_length_parser = subparsers.add_parser(
        "audit-active-goal-length",
        help="measure whether prompt length predicts whether active goals remain",
    )
    goal_length_parser.add_argument("--model", default=DEFAULT_TOKENIZER_MODEL)
    goal_length_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    goal_length_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    goal_length_parser.add_argument(
        "--records", type=Path, default=DEFAULT_GOAL_LENGTH_RECORDS
    )
    goal_length_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_GOAL_LENGTH_SUMMARY
    )
    goal_length_parser.add_argument(
        "--report", type=Path, default=DEFAULT_GOAL_LENGTH_REPORT
    )
    goal_length_parser.add_argument("--batch-size", type=int, default=512)
    goal_length_parser.add_argument("--bins", type=int, default=10)
    transition_audit_parser = subparsers.add_parser(
        "audit-reprover-transitions",
        help="derive preliminary four-way tactic outcomes from ReProver attempts",
    )
    transition_audit_parser.add_argument(
        "--input", type=Path, default=DEFAULT_TRANSITION_SOURCE
    )
    transition_audit_parser.add_argument(
        "--records", type=Path, default=DEFAULT_TRANSITION_AUDIT_RECORDS
    )
    transition_audit_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_TRANSITION_AUDIT_SUMMARY
    )
    transition_audit_parser.add_argument(
        "--report", type=Path, default=DEFAULT_TRANSITION_AUDIT_REPORT
    )
    transition_audit_parser.add_argument(
        "--samples", type=Path, default=DEFAULT_TRANSITION_AUDIT_SAMPLES
    )
    transition_audit_parser.add_argument(
        "--samples-per-label", type=int, default=10
    )
    transition_prepare_parser = subparsers.add_parser(
        "prepare-reprover-transition-pilot",
        help="select clean post-by checkpoints for the four-way transition pilot",
    )
    transition_prepare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_TRANSITION_SOURCE
    )
    transition_prepare_parser.add_argument(
        "--output", type=Path, default=DEFAULT_TRANSITION_PILOT_DIRECTORY
    )
    transition_combine_parser = subparsers.add_parser(
        "combine-reprover-transition-proposals",
        help="combine and deduplicate beam and sampled transition proposals",
    )
    transition_combine_parser.add_argument(
        "--checkpoints", type=Path, default=DEFAULT_TRANSITION_PILOT_CHECKPOINTS
    )
    transition_combine_parser.add_argument(
        "--proposals", type=Path, action="append", required=True
    )
    transition_combine_parser.add_argument(
        "--output", type=Path, default=DEFAULT_TRANSITION_PILOT_PROPOSALS
    )
    transition_combine_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_TRANSITION_PILOT_COMBINATION
    )
    transition_evaluate_parser = subparsers.add_parser(
        "evaluate-reprover-transitions",
        help="same-path Lean evaluation and four-way transition labeling",
    )
    transition_evaluate_parser.add_argument(
        "--checkpoints", type=Path, default=DEFAULT_TRANSITION_PILOT_CHECKPOINTS
    )
    transition_evaluate_parser.add_argument(
        "--proposals", type=Path, default=DEFAULT_TRANSITION_PILOT_PROPOSALS
    )
    transition_evaluate_parser.add_argument(
        "--results", type=Path, default=DEFAULT_TRANSITION_PILOT_RESULTS
    )
    transition_evaluate_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_TRANSITION_PILOT_SUMMARY
    )
    transition_evaluate_parser.add_argument(
        "--report", type=Path, default=DEFAULT_TRANSITION_PILOT_REPORT
    )
    transition_evaluate_parser.add_argument("--lean-batch-size", type=int, default=50)
    transition_merge_parser = subparsers.add_parser(
        "merge-reprover-transition-evaluation",
        help="merge and validate parallel same-path transition results",
    )
    transition_merge_parser.add_argument(
        "--checkpoints", type=Path, default=DEFAULT_TRANSITION_PILOT_CHECKPOINTS
    )
    transition_merge_parser.add_argument(
        "--proposals", type=Path, default=DEFAULT_TRANSITION_PILOT_PROPOSALS
    )
    transition_merge_parser.add_argument("--parts", type=Path, required=True)
    transition_merge_parser.add_argument(
        "--results", type=Path, default=DEFAULT_TRANSITION_PILOT_RESULTS
    )
    transition_merge_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_TRANSITION_PILOT_SUMMARY
    )
    transition_merge_parser.add_argument(
        "--report", type=Path, default=DEFAULT_TRANSITION_PILOT_REPORT
    )
    probe_labels_parser = subparsers.add_parser(
        "prepare-active-goal-probe-labels",
        help="derive validation/test active-goal labels directly from Lean targets",
    )
    probe_labels_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    probe_labels_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    probe_labels_parser.add_argument(
        "--output", type=Path, default=DEFAULT_PROBE_LABEL_DIRECTORY
    )
    probe_labels_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_PROBE_LABEL_SUMMARY
    )
    probe_labels_parser.add_argument(
        "--report", type=Path, default=DEFAULT_PROBE_LABEL_REPORT
    )
    probe_plan_parser = subparsers.add_parser(
        "prepare-active-goal-probe-plan",
        help="freeze validation folds, matched controls, and pilot manifests",
    )
    probe_plan_parser.add_argument(
        "--labels", type=Path, default=DEFAULT_PROBE_LABEL_DIRECTORY
    )
    probe_plan_parser.add_argument(
        "--length-records", type=Path, default=DEFAULT_GOAL_LENGTH_RECORDS
    )
    probe_plan_parser.add_argument(
        "--output", type=Path, default=DEFAULT_PROBE_PLAN_DIRECTORY
    )
    probe_plan_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_PROBE_PLAN_SUMMARY
    )
    probe_plan_parser.add_argument(
        "--report", type=Path, default=DEFAULT_PROBE_PLAN_REPORT
    )
    probe_plan_parser.add_argument("--folds", type=int, default=DEFAULT_PROBE_FOLDS)
    probe_plan_parser.add_argument(
        "--pilot-per-split", type=int, default=DEFAULT_PROBE_PILOT_PER_SPLIT
    )
    probe_plan_parser.add_argument("--seed", default=DEFAULT_PROBE_PLAN_SEED)
    activation_parser = subparsers.add_parser(
        "extract-active-goal-probe-activations",
        help="save final-prompt-token hidden states for a frozen probe manifest",
    )
    activation_parser.add_argument("--manifest", type=Path, required=True)
    activation_parser.add_argument("--output", type=Path, required=True)
    activation_parser.add_argument("--model", required=True)
    activation_parser.add_argument("--model-key", required=True)
    activation_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    activation_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    activation_parser.add_argument("--batch-size", type=int, default=16)
    activation_parser.add_argument("--shard-size", type=int, default=256)
    activation_parser.add_argument(
        "--device", choices=("cuda", "cpu"), default="cuda"
    )
    activation_validation_parser = subparsers.add_parser(
        "validate-active-goal-probe-pilot-activations",
        help="verify complete and aligned base/SFT pilot activation shards",
    )
    activation_validation_parser.add_argument(
        "--input", type=Path, default=DEFAULT_PILOT_ACTIVATION_ROOT
    )
    activation_validation_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_PILOT_ACTIVATION_VALIDATION
    )
    activation_validation_parser.add_argument(
        "--report", type=Path, default=DEFAULT_PILOT_ACTIVATION_REPORT
    )
    full_activation_validation_parser = subparsers.add_parser(
        "validate-active-goal-probe-full-activations",
        help="verify complete and aligned base/SFT full activation shards",
    )
    full_activation_validation_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FULL_ACTIVATION_ROOT
    )
    full_activation_validation_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_FULL_ACTIVATION_VALIDATION
    )
    full_activation_validation_parser.add_argument(
        "--report", type=Path, default=DEFAULT_FULL_ACTIVATION_REPORT
    )
    probe_train_parser = subparsers.add_parser(
        "train-active-goal-probe-pilot",
        help="train regularized linear probes on selected pilot representations",
    )
    probe_train_parser.add_argument("--activations", type=Path, required=True)
    probe_train_parser.add_argument("--output", type=Path, required=True)
    probe_train_parser.add_argument("--model-key", required=True)
    probe_train_parser.add_argument(
        "--layers", nargs="+", type=int, default=DEFAULT_PROBE_LAYERS
    )
    probe_train_parser.add_argument(
        "--regularization-grid",
        nargs="+",
        type=float,
        default=DEFAULT_REGULARIZATION_GRID,
    )
    probe_train_parser.add_argument("--seed", type=int, default=DEFAULT_PROBE_CLASSIFIER_SEED)
    probe_train_parser.add_argument("--max-iterations", type=int, default=5000)
    probe_train_parser.add_argument(
        "--random-control-repeats",
        type=int,
        default=DEFAULT_RANDOM_CONTROL_REPEATS,
    )
    probe_compare_parser = subparsers.add_parser(
        "compare-active-goal-probe-pilot",
        help="validate and compare base/SFT pilot linear-probe results",
    )
    probe_compare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_PILOT_PROBE_ROOT
    )
    probe_compare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_PILOT_PROBE_COMPARISON
    )
    probe_compare_parser.add_argument(
        "--report", type=Path, default=DEFAULT_PILOT_PROBE_REPORT
    )
    full_probe_train_parser = subparsers.add_parser(
        "train-active-goal-probe-full-layer",
        help="train one full-data active-goal classifier layer",
    )
    full_probe_train_parser.add_argument("--activations", type=Path, required=True)
    full_probe_train_parser.add_argument("--output", type=Path, required=True)
    full_probe_train_parser.add_argument("--model-key", required=True)
    full_probe_train_parser.add_argument("--layer", type=int, required=True)
    full_probe_train_parser.add_argument(
        "--matched-test", type=Path, default=DEFAULT_MATCHED_TEST_MANIFEST
    )
    full_probe_train_parser.add_argument(
        "--regularization-grid",
        nargs="+",
        type=float,
        default=DEFAULT_REGULARIZATION_GRID,
    )
    full_probe_train_parser.add_argument(
        "--seed", type=int, default=DEFAULT_PROBE_CLASSIFIER_SEED
    )
    full_probe_train_parser.add_argument(
        "--max-iterations", type=int, default=5000
    )
    full_probe_train_parser.add_argument(
        "--random-control-repeats",
        type=int,
        default=DEFAULT_RANDOM_CONTROL_REPEATS,
    )
    full_probe_compare_parser = subparsers.add_parser(
        "compare-active-goal-probe-full",
        help="merge and compare every full-data base/SFT layer probe",
    )
    full_probe_compare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FULL_PROBE_ROOT
    )
    full_probe_compare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_FULL_PROBE_COMPARISON
    )
    full_probe_compare_parser.add_argument(
        "--report", type=Path, default=DEFAULT_FULL_PROBE_REPORT
    )
    full_probe_analysis_parser = subparsers.add_parser(
        "analyze-active-goal-probe-full",
        help="add proof-level uncertainty intervals and a plot to full probes",
    )
    full_probe_analysis_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FULL_PROBE_ROOT
    )
    full_probe_analysis_parser.add_argument(
        "--comparison", type=Path, default=DEFAULT_FULL_PROBE_COMPARISON
    )
    full_probe_analysis_parser.add_argument(
        "--test-manifest", type=Path, default=DEFAULT_FULL_TEST_MANIFEST
    )
    full_probe_analysis_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_FULL_PROBE_ANALYSIS
    )
    full_probe_analysis_parser.add_argument(
        "--csv", type=Path, default=DEFAULT_FULL_PROBE_ANALYSIS_CSV
    )
    full_probe_analysis_parser.add_argument(
        "--report", type=Path, default=DEFAULT_FULL_PROBE_ANALYSIS_REPORT
    )
    full_probe_analysis_parser.add_argument(
        "--plot", type=Path, default=DEFAULT_FULL_PROBE_ANALYSIS_PLOT
    )
    full_probe_analysis_parser.add_argument(
        "--bootstrap-repetitions",
        type=int,
        default=DEFAULT_PROBE_BOOTSTRAP_REPETITIONS,
    )
    full_probe_analysis_parser.add_argument(
        "--seed", type=int, default=DEFAULT_PROBE_BOOTSTRAP_SEED
    )
    goal_count_prepare_parser = subparsers.add_parser(
        "prepare-goal-count-probe",
        help="derive zero/one/multiple-goal labels and frozen probe manifests",
    )
    goal_count_prepare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    goal_count_prepare_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    goal_count_prepare_parser.add_argument(
        "--active-goal-plan", type=Path, default=DEFAULT_PROBE_PLAN_DIRECTORY
    )
    goal_count_prepare_parser.add_argument(
        "--output", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_ROOT
    )
    goal_count_prepare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_SUMMARY
    )
    goal_count_prepare_parser.add_argument(
        "--report", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_REPORT
    )
    goal_count_prepare_parser.add_argument("--seed", default=DEFAULT_GOAL_COUNT_PROBE_SEED)
    goal_count_train_parser = subparsers.add_parser(
        "train-goal-count-probe-layer",
        help="train one zero/one/multiple-goal classifier layer",
    )
    goal_count_train_parser.add_argument("--activations", type=Path, required=True)
    goal_count_train_parser.add_argument(
        "--manifests", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_ROOT
    )
    goal_count_train_parser.add_argument("--output", type=Path, required=True)
    goal_count_train_parser.add_argument("--model-key", required=True)
    goal_count_train_parser.add_argument("--layer", type=int, required=True)
    goal_count_train_parser.add_argument(
        "--regularization-grid",
        nargs="+",
        type=float,
        default=DEFAULT_REGULARIZATION_GRID,
    )
    goal_count_train_parser.add_argument(
        "--seed", type=int, default=DEFAULT_PROBE_CLASSIFIER_SEED
    )
    goal_count_train_parser.add_argument("--max-iterations", type=int, default=2000)
    goal_count_train_parser.add_argument(
        "--random-control-repeats",
        type=int,
        default=DEFAULT_RANDOM_CONTROL_REPEATS,
    )
    goal_count_compare_parser = subparsers.add_parser(
        "compare-goal-count-probes",
        help="merge and compare every base/SFT goal-count layer probe",
    )
    goal_count_compare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_OUTPUT
    )
    goal_count_compare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_COMPARISON
    )
    goal_count_compare_parser.add_argument(
        "--report", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_RESULTS_REPORT
    )
    goal_count_analysis_parser = subparsers.add_parser(
        "analyze-goal-count-probe-full",
        help="add proof-level uncertainty intervals and a plot to goal-count probes",
    )
    goal_count_analysis_parser.add_argument(
        "--input", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_OUTPUT
    )
    goal_count_analysis_parser.add_argument(
        "--comparison", type=Path, default=DEFAULT_GOAL_COUNT_PROBE_COMPARISON
    )
    goal_count_analysis_parser.add_argument(
        "--test-manifest", type=Path, default=DEFAULT_GOAL_COUNT_TEST_MANIFEST
    )
    goal_count_analysis_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_GOAL_COUNT_ANALYSIS
    )
    goal_count_analysis_parser.add_argument(
        "--csv", type=Path, default=DEFAULT_GOAL_COUNT_ANALYSIS_CSV
    )
    goal_count_analysis_parser.add_argument(
        "--report", type=Path, default=DEFAULT_GOAL_COUNT_ANALYSIS_REPORT
    )
    goal_count_analysis_parser.add_argument(
        "--plot", type=Path, default=DEFAULT_GOAL_COUNT_ANALYSIS_PLOT
    )
    goal_count_analysis_parser.add_argument(
        "--bootstrap-repetitions",
        type=int,
        default=DEFAULT_PROBE_BOOTSTRAP_REPETITIONS,
    )
    goal_count_analysis_parser.add_argument(
        "--seed", type=int, default=DEFAULT_PROBE_BOOTSTRAP_SEED
    )
    baseline_prepare_parser = subparsers.add_parser(
        "prepare-qwen-baseline",
        help="freeze a reproducible validation sample for the pretrained baseline",
    )
    baseline_prepare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    baseline_prepare_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    baseline_prepare_parser.add_argument(
        "--output", type=Path, default=DEFAULT_BASELINE_SAMPLE
    )
    baseline_prepare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_BASELINE_SAMPLE_SUMMARY
    )
    baseline_prepare_parser.add_argument("--count", type=int, default=DEFAULT_BASELINE_COUNT)
    baseline_prepare_parser.add_argument("--seed", default=DEFAULT_BASELINE_SEED)
    baseline_generate_parser = subparsers.add_parser(
        "generate-qwen-baseline",
        help="generate pretrained Qwen predictions for the frozen sample",
    )
    baseline_generate_parser.add_argument(
        "--sample", type=Path, default=DEFAULT_BASELINE_SAMPLE
    )
    baseline_generate_parser.add_argument(
        "--output", type=Path, default=DEFAULT_BASELINE_PREDICTIONS
    )
    baseline_generate_parser.add_argument("--model", default=DEFAULT_TOKENIZER_MODEL)
    baseline_generate_parser.add_argument(
        "--batch-size", type=int, default=DEFAULT_BASELINE_BATCH_SIZE
    )
    baseline_generate_parser.add_argument(
        "--max-new-tokens", type=int, default=DEFAULT_MAX_NEW_TOKENS
    )
    baseline_evaluate_parser = subparsers.add_parser(
        "evaluate-qwen-baseline",
        help="score pretrained predictions against the frozen validation targets",
    )
    baseline_evaluate_parser.add_argument(
        "--sample", type=Path, default=DEFAULT_BASELINE_SAMPLE
    )
    baseline_evaluate_parser.add_argument(
        "--predictions", type=Path, default=DEFAULT_BASELINE_PREDICTIONS
    )
    baseline_evaluate_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_BASELINE_SUMMARY
    )
    baseline_evaluate_parser.add_argument(
        "--report", type=Path, default=DEFAULT_BASELINE_REPORT
    )
    baseline_evaluate_parser.add_argument(
        "--purpose", default=DEFAULT_BASELINE_PURPOSE
    )
    baseline_evaluate_parser.add_argument("--title", default=DEFAULT_BASELINE_TITLE)
    baseline_evaluate_parser.add_argument(
        "--split", choices=("validation", "test"), default="validation"
    )
    baseline_evaluate_parser.add_argument("--workers", type=int, default=1)
    baseline_evaluate_parser.add_argument(
        "--skip-character-similarity", action="store_true"
    )
    prediction_audit_parser = subparsers.add_parser(
        "audit-qwen-predictions",
        help="classify every difference between Qwen predictions and references",
    )
    prediction_audit_parser.add_argument("--sample", type=Path, required=True)
    prediction_audit_parser.add_argument("--predictions", type=Path, required=True)
    prediction_audit_parser.add_argument("--summary", type=Path, required=True)
    prediction_audit_parser.add_argument("--cases", type=Path)
    prediction_audit_parser.add_argument("--report", type=Path, required=True)
    prediction_audit_parser.add_argument("--all-cases-report", type=Path)
    prediction_audit_parser.add_argument(
        "--split", choices=("validation", "test"), default="validation"
    )
    prediction_audit_parser.add_argument(
        "--title", default="Qwen SFT validation error audit"
    )
    prediction_audit_parser.add_argument(
        "--skip-character-similarity", action="store_true"
    )
    heldout_prepare_parser = subparsers.add_parser(
        "prepare-qwen-heldout-test",
        help="prepare every untouched test example for parallel Qwen evaluation",
    )
    heldout_prepare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    heldout_prepare_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    heldout_prepare_parser.add_argument(
        "--sample", type=Path, default=DEFAULT_HELDOUT_SAMPLE
    )
    heldout_prepare_parser.add_argument(
        "--shards", type=Path, default=DEFAULT_HELDOUT_SHARDS
    )
    heldout_prepare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_HELDOUT_PREPARATION
    )
    heldout_prepare_parser.add_argument(
        "--parts", type=int, default=DEFAULT_HELDOUT_PARTS
    )
    heldout_merge_parser = subparsers.add_parser(
        "merge-qwen-heldout-test",
        help="merge and score every held-out Qwen test prediction",
    )
    heldout_merge_parser.add_argument(
        "--sample", type=Path, default=DEFAULT_HELDOUT_SAMPLE
    )
    heldout_merge_parser.add_argument(
        "--shards", type=Path, default=DEFAULT_HELDOUT_SHARDS
    )
    heldout_merge_parser.add_argument(
        "--prediction-parts", type=Path, default=DEFAULT_HELDOUT_PREDICTION_PARTS
    )
    heldout_merge_parser.add_argument(
        "--output", type=Path, default=DEFAULT_HELDOUT_PREDICTIONS
    )
    heldout_merge_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_HELDOUT_SUMMARY
    )
    heldout_merge_parser.add_argument(
        "--report", type=Path, default=DEFAULT_HELDOUT_REPORT
    )
    heldout_merge_parser.add_argument(
        "--parts", type=int, default=DEFAULT_HELDOUT_PARTS
    )
    heldout_merge_parser.add_argument("--workers", type=int, default=1)
    heldout_merge_parser.add_argument(
        "--skip-character-similarity", action="store_true"
    )
    sft_prepare_parser = subparsers.add_parser(
        "prepare-qwen-sft-smoke",
        help="freeze a training-only sample for the full-weight SFT smoke run",
    )
    sft_prepare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    sft_prepare_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    sft_prepare_parser.add_argument("--output", type=Path, default=DEFAULT_SFT_SAMPLE)
    sft_prepare_parser.add_argument(
        "--output-index", type=Path, default=DEFAULT_SFT_INDEX
    )
    sft_prepare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_SFT_SAMPLE_SUMMARY
    )
    sft_prepare_parser.add_argument("--model", default=DEFAULT_TOKENIZER_MODEL)
    sft_prepare_parser.add_argument("--count", type=int, default=DEFAULT_SFT_COUNT)
    sft_prepare_parser.add_argument(
        "--max-sequence-length",
        type=int,
        default=DEFAULT_SFT_MAX_SEQUENCE_LENGTH,
    )
    sft_prepare_parser.add_argument("--seed", default=DEFAULT_SFT_SEED)
    stress_prepare_parser = subparsers.add_parser(
        "prepare-qwen-sft-4gpu-stress",
        help="freeze the longest training examples for the four-GPU memory test",
    )
    stress_prepare_parser.add_argument(
        "--input", type=Path, default=DEFAULT_FINAL_DATASET
    )
    stress_prepare_parser.add_argument(
        "--index", type=Path, default=DEFAULT_FINAL_INDEX
    )
    stress_prepare_parser.add_argument(
        "--audit", type=Path, default=DEFAULT_TOKEN_AUDIT_SUMMARY
    )
    stress_prepare_parser.add_argument(
        "--output", type=Path, default=DEFAULT_STRESS_SAMPLE
    )
    stress_prepare_parser.add_argument(
        "--output-index", type=Path, default=DEFAULT_STRESS_INDEX
    )
    stress_prepare_parser.add_argument(
        "--summary", type=Path, default=DEFAULT_STRESS_SUMMARY
    )
    stress_prepare_parser.add_argument(
        "--count", type=int, default=DEFAULT_STRESS_COUNT
    )
    stress_prepare_parser.add_argument(
        "--max-sequence-length", type=int, default=8192
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface."""
    args = build_parser().parse_args(argv)
    if args.command == "extract-fixtures":
        output_file = extract_fixtures(args.output)
        print(f"Raw proof states: {output_file}")
    elif args.command == "build-fixture-prefixes":
        count = build_base_prefix_records(args.traces, args.output, engine=args.engine)
        print(f"Canonical base prefixes: {args.output} ({count} records)")
    elif args.command == "build-fixture-training":
        count = build_training_records(args.canonical, args.output)
        print(f"Model-facing training records: {args.output} ({count} records)")
    elif args.command == "extract-context-pilot":
        context_count, declaration_count = extract_context_pilot(args.output)
        print(
            f"Context pilot: {context_count} shared contexts for "
            f"{declaration_count} declarations in {args.output}"
        )
    elif args.command == "build-mathlib-pilot":
        theorem_count, record_count = build_mathlib_pilot(
            args.canonical, args.training, args.contexts
        )
        print(
            f"Mathlib pilot: {record_count} records from "
            f"{theorem_count} theorems"
        )
        print(f"Canonical records: {args.canonical}")
        print(f"Model-facing records: {args.training}")
    elif args.command == "build-mathlib-pilot-report":
        count = build_theorem_walkthrough(
            args.canonical, args.output, args.theorem
        )
        print(
            f"Mathlib pilot walkthrough: {args.output} "
            f"({count} cursor positions)"
        )
    elif args.command == "build-mathlib-stage2":
        summary = build_mathlib_stage2(
            args.canonical, args.training, args.summary, args.contexts
        )
        print(
            f"Mathlib Stage 2: {summary['records']} records "
            f"({summary['token_prefix_records']} token prefixes and "
            f"{summary['completion_records']} completions) from "
            f"{summary['selected_declarations']} declarations"
        )
        print(f"Canonical records: {args.canonical}")
        print(f"Model-facing records: {args.training}")
        print(f"Summary: {args.summary}")
    elif args.command == "verify-mathlib-stage2-reference":
        (
            declaration_count,
            record_count,
            diagnostic_matches,
            diagnostic_differences,
        ) = verify_stage2_reference(args.canonical, args.contexts)
        print(
            f"Reference verification: {record_count} matching goal states from "
            f"{declaration_count} declarations; diagnostics: "
            f"{diagnostic_matches} exact, {diagnostic_differences} changed by "
            "reference query comments"
        )
    elif args.command == "build-corpus-inventory":
        inventory = build_corpus_inventory(args.json, args.report)
        totals = inventory["totals"]
        print(
            f"Corpus inventory: {totals['files']} files, "
            f"{totals['eligible_declarations']} eligible declarations, "
            f"{totals['expected_prefix_records']} expected records"
        )
        print(f"Inventory JSON: {args.json}")
        print(f"Readable report: {args.report}")
    elif args.command == "inventory-mathlib-manifest":
        inventory = build_manifest_inventory(
            args.manifest,
            args.json,
            args.report,
            progress=lambda message: print(message, flush=True),
        )
        totals = inventory["totals"]
        print(
            f"Manifest inventory: {totals['files']} files, "
            f"{totals['eligible_declarations']} eligible declarations, "
            f"{totals['expected_prefix_records']} expected records"
        )
        print(f"Inventory JSON: {args.json}")
        print(f"Readable report: {args.report}")
    elif args.command == "build-mathlib-shards":
        summary = build_mathlib_shards(
            args.manifest,
            args.output,
            force=args.force,
            run_summary_file=args.run_summary,
            progress=lambda message: print(message, flush=True),
        )
        print(
            f"Shard run {summary['state']}: {summary['files_built']} built, "
            f"{summary['files_skipped']} skipped, "
            f"{summary['files_failed']} failed; "
            f"{summary['records']} records"
        )
        summary_file = args.run_summary or args.output / "run_summary.json"
        print(f"Run summary: {summary_file}")
        if summary["state"] == "failed":
            return 1
    elif args.command == "partition-mathlib-manifest":
        plan = write_manifest_parts(
            args.manifest,
            args.inventory,
            args.output,
            part_count=args.parts,
            per_file_overhead=args.per_file_overhead,
        )
        expected = plan["source_inventory"]["expected_records"]
        workloads = [part["estimated_work_units"] for part in plan["parts"]]
        print(
            f"Partition plan: {plan['source_manifest']['files']} files and "
            f"{expected} expected records across {plan['part_count']} parts"
        )
        print(
            f"Estimated work range: {min(workloads)}-{max(workloads)} units"
        )
        print(f"Plan: {args.output / 'plan.json'}")
    elif args.command == "validate-mathlib-shards":
        summary = validate_mathlib_shards(
            args.manifest,
            args.inventory,
            args.output,
            args.summary,
        )
        print(
            f"Shard validation {summary['state']}: "
            f"{summary['files_valid']} valid, "
            f"{summary['files_invalid']} invalid; "
            f"{summary['records']} records"
        )
        summary_file = args.summary or args.output / "validation_summary.json"
        print(f"Validation summary: {summary_file}")
        if summary["state"] != "complete":
            return 1
    elif args.command == "audit-positive-dataset":
        summary = audit_positive_dataset(
            args.manifest,
            args.input,
            args.json,
            args.report,
            args.samples,
        )
        print(
            f"Positive dataset audit {summary['quality_gate']['state']}: "
            f"{summary['counts']['records']} records from "
            f"{summary['counts']['declarations']} proofs"
        )
        print(f"Audit JSON: {args.json}")
        print(f"Readable report: {args.report}")
        print(f"Readable samples: {args.samples}")
        if summary["quality_gate"]["state"] != "passed":
            return 1
    elif args.command == "split-positive-dataset":
        summary = split_positive_dataset(
            args.manifest,
            args.input,
            args.assignments,
            args.summary,
            args.report,
            args.seed,
        )
        print(
            f"Positive dataset split complete: "
            f"{summary['coverage']['proofs']} proofs and "
            f"{summary['coverage']['records']} records"
        )
        for split, values in summary["splits"].items():
            print(
                f"  {split}: {values['proofs']} proofs, "
                f"{values['records']} records"
            )
        print(f"Assignments: {args.assignments}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "prepare-reprover-pilot":
        checkpoints = prepare_reprover_checkpoints(
            args.manifest,
            args.input,
            args.assignments,
            args.output,
            count=(
                None
                if args.all_eligible or args.max_per_parent is not None
                else args.count
            ),
            seed=args.seed,
            max_state_characters=args.max_state_characters,
            max_state_utf8_bytes=args.max_state_utf8_bytes,
            splits=tuple(args.splits),
            required_checkpoints_file=args.required_checkpoints,
            additional_output_file=args.additional_output,
            max_per_parent=args.max_per_parent,
            require_line_break=not args.allow_inline,
        )
        print(
            f"ReProver checkpoints prepared: {len(checkpoints)} checkpoints from "
            f"{len({record['parent_id'] for record in checkpoints})} proofs"
        )
        print(f"Checkpoints: {args.output}")
    elif args.command == "generate-reprover-pilot":
        proposals = generate_reprover_proposals(
            args.checkpoints,
            args.output,
            model_name=args.model,
            revision=args.revision,
            candidates_per_state=args.candidates,
            batch_size=args.batch_size,
            device=args.device,
            max_input_tokens=args.max_input_tokens,
            max_new_tokens=args.max_new_tokens,
            generation_method=args.generation_method,
            temperature=args.temperature,
            top_p=args.top_p,
            seed=args.generation_seed,
            proposal_namespace=args.proposal_namespace,
            progress=lambda message: print(message, flush=True),
        )
        print(f"ReProver generation complete: {len(proposals)} proposals")
        print(f"Proposals: {args.output}")
    elif args.command == "evaluate-reprover-pilot":
        summary = evaluate_reprover_proposals(
            args.checkpoints,
            args.proposals,
            args.results,
            args.summary,
            args.report,
            lean_batch_size=args.lean_batch_size,
        )
        print(
            f"ReProver compatibility evaluation complete: "
            f"{summary['counts']['proposals']} proposals"
        )
        for category, count in summary["counts"]["outcomes"].items():
            print(f"  {category}: {count}")
        print(f"Results: {args.results}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "partition-reprover-evaluation":
        plan = partition_reprover_evaluation(
            args.checkpoints,
            args.proposals,
            args.output,
            part_count=args.parts,
            lean_batch_size=args.lean_batch_size,
            per_batch_overhead=args.per_batch_overhead,
        )
        work = [part["estimated_work_units"] for part in plan["parts"]]
        print(
            f"ReProver evaluation partitioned: {plan['totals']['proposals']} "
            f"proposals across {plan['part_count']} parts"
        )
        print(f"Estimated work range: {min(work)}-{max(work)}")
        print(f"Plan: {args.output / 'plan.json'}")
    elif args.command == "merge-reprover-evaluation":
        summary = merge_reprover_evaluation(
            args.checkpoints,
            args.proposals,
            args.parts,
            args.results,
            args.summary,
            args.report,
        )
        print(
            f"Parallel ReProver evaluation merged: "
            f"{summary['counts']['proposals']} proposals"
        )
        print(f"Results: {args.results}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "combine-reprover-runs":
        summary = combine_reprover_runs(
            args.checkpoints,
            args.run_dir,
            args.proposals,
            args.results,
            args.summary,
            args.report,
        )
        print(
            f"Complete ReProver runs combined: "
            f"{summary['counts']['checkpoints']} checkpoints and "
            f"{summary['counts']['proposals']} proposals"
        )
        print(f"Results: {args.results}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "build-final-dataset":
        summary = build_final_dataset(
            args.manifest,
            args.input,
            args.assignments,
            args.reprover,
            args.output,
            args.index,
            args.summary,
            args.exclusions,
            args.report,
            max_positive_target_characters=args.max_positive_target_characters,
        )
        print(
            f"Final dataset complete: {summary['counts']['records']} examples "
            f"({summary['counts']['positive']} positive, "
            f"{summary['counts']['reprover']} ReProver)"
        )
        for split, counts in summary["splits"].items():
            print(f"  {split}: {counts['records']} examples")
        print(f"Model files: {args.output}")
        print(f"Separate analysis index: {args.index}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "audit-tokenization":
        summary = audit_tokenization(
            args.input,
            args.index,
            args.summary,
            args.report,
            model_name=args.model,
            batch_size=args.batch_size,
        )
        combined = summary["overall"]["combined"]
        print(
            f"Tokenization audit complete: {summary['counts']['records']} examples"
        )
        print(
            f"Combined tokens: median={combined['p50']}, "
            f"p99={combined['p99']}, maximum={combined['p100']}"
        )
        for threshold in summary["thresholds"]:
            exceeds = summary["overall"]["combined_exceeds"][str(threshold)]
            print(f"  over {threshold}: {exceeds}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "audit-active-goal-length":
        summary = audit_active_goal_length(
            args.input,
            args.index,
            args.records,
            args.summary,
            args.report,
            model_name=args.model,
            batch_size=args.batch_size,
            bin_count=args.bins,
            progress=lambda message: print(message, flush=True),
        )
        rule = summary["length_only_control"]["rule"]
        test_metrics = summary["length_only_control"]["metrics"]["test"]["all"]
        print(
            f"Active-goal length audit complete: "
            f"{summary['counts']['records']} examples"
        )
        print(
            f"Length-only test balanced accuracy: "
            f"{test_metrics['balanced_accuracy']:.2%}"
        )
        print(
            f"Fitted rule: {rule['direction']} at "
            f"{rule['threshold_tokens']} prompt tokens"
        )
        print(f"Analysis records: {args.records}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "audit-reprover-transitions":
        summary = audit_reprover_transitions(
            args.input,
            args.records,
            args.summary,
            args.report,
            args.samples,
            sample_per_label=args.samples_per_label,
        )
        counts = summary["counts"]
        print(
            f"ReProver transition audit {summary['quality_gate']['state']}: "
            f"{counts['labeled']} labeled of {counts['results']} proposals"
        )
        for label in ("error", "unchanged", "changed_open", "closed"):
            print(f"  {label}: {counts['labels'].get(label, 0)}")
        print(f"Compact records: {args.records}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
        print(f"Readable samples: {args.samples}")
        if summary["quality_gate"]["state"] != "passed":
            return 1
    elif args.command == "prepare-reprover-transition-pilot":
        summary = prepare_reprover_transition_pilot(args.input, args.output)
        counts = summary["counts"]
        print(
            f"Clean ReProver transition pilot prepared: "
            f"{counts['checkpoints']} post-by checkpoints and "
            f"{counts['beam_proposals']} saved beam proposals"
        )
        for split, values in counts["splits"].items():
            print(
                f"  {split}: {values['checkpoints']} checkpoints from "
                f"{values['parents']} proofs"
            )
        print(f"Pilot directory: {args.output}")
    elif args.command == "combine-reprover-transition-proposals":
        summary = combine_reprover_transition_proposals(
            args.checkpoints,
            args.proposals,
            args.output,
            args.summary,
        )
        counts = summary["counts"]
        print(
            f"Transition proposals combined: {counts['retained_proposals']} kept, "
            f"{counts['removed_exact_tactic_duplicates']} exact duplicates removed"
        )
        print(f"Proposals: {args.output}")
        print(f"Summary: {args.summary}")
    elif args.command == "evaluate-reprover-transitions":
        summary = evaluate_reprover_transitions(
            args.checkpoints,
            args.proposals,
            args.results,
            args.summary,
            args.report,
            lean_batch_size=args.lean_batch_size,
        )
        print(
            f"Same-path transition evaluation {summary['state']}: "
            f"{summary['counts']['proposals']} proposals"
        )
        for label in ("error", "unchanged", "changed_open", "closed"):
            print(f"  {label}: {summary['counts']['labels'].get(label, 0)}")
        print(f"Results: {args.results}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
        if summary["state"] != "complete":
            return 1
    elif args.command == "merge-reprover-transition-evaluation":
        summary = merge_reprover_transition_evaluation(
            args.checkpoints,
            args.proposals,
            args.parts,
            args.results,
            args.summary,
            args.report,
        )
        print(
            f"Parallel transition evaluation merged: "
            f"{summary['counts']['proposals']} proposals"
        )
        for label in ("error", "unchanged", "changed_open", "closed"):
            print(f"  {label}: {summary['counts']['labels'].get(label, 0)}")
        print(f"Results: {args.results}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
        if summary["state"] != "complete":
            return 1
    elif args.command == "prepare-active-goal-probe-labels":
        summary = prepare_active_goal_probe_labels(
            args.input,
            args.index,
            args.output,
            args.summary,
            args.report,
        )
        print("Active-goal probe labels prepared from Lean targets")
        for split, counts in summary["splits"].items():
            print(
                f"  {split}: {counts['records']} examples from "
                f"{counts['parents']} proof parents "
                f"({counts['labels']['active_goals']} active, "
                f"{counts['labels']['no_active_goals']} no active goals)"
            )
        print(f"Label files: {args.output}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "prepare-active-goal-probe-plan":
        summary = prepare_active_goal_probe_plan(
            args.labels,
            args.length_records,
            args.output,
            args.summary,
            args.report,
            fold_count=args.folds,
            pilot_per_split=args.pilot_per_split,
            seed=args.seed,
        )
        print("Active-goal probe experiment plan prepared")
        for name, counts in summary["datasets"].items():
            print(
                f"  {name}: {counts['records']} examples from "
                f"{counts['parents']} proof parents"
            )
        print(
            f"Matched-test retention: "
            f"{summary['matched_test_retention']:.2%}"
        )
        print(f"Manifests: {args.output}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "extract-active-goal-probe-activations":
        state = extract_active_goal_probe_activations(
            args.manifest,
            args.output,
            model_name=args.model,
            model_key=args.model_key,
            dataset_directory=args.input,
            index_directory=args.index,
            batch_size=args.batch_size,
            shard_size=args.shard_size,
            device=args.device,
            progress=lambda message: print(message, flush=True),
        )
        shape = state["activation_shape"]
        print(
            f"Probe activations complete: {shape[0]} examples, "
            f"{shape[1]} representations, hidden size {shape[2]}"
        )
        print(f"State: {args.output / 'state.json'}")
    elif args.command == "validate-active-goal-probe-pilot-activations":
        summary = validate_active_goal_probe_pilot_activations(
            args.input,
            args.summary,
            args.report,
        )
        print("Active-goal probe pilot activations validated")
        for split, values in summary["splits"].items():
            print(
                f"  {split}: {values['records']} examples, "
                f"{values['representation_count']} representations, "
                f"hidden size {values['hidden_size']}"
            )
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "validate-active-goal-probe-full-activations":
        summary = validate_active_goal_probe_full_activations(
            args.input,
            args.summary,
            args.report,
        )
        print("Active-goal probe full activations validated")
        for split, values in summary["splits"].items():
            print(
                f"  {split}: {values['records']} examples, "
                f"{values['representation_count']} representations, "
                f"hidden size {values['hidden_size']}"
            )
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "train-active-goal-probe-pilot":
        summary = train_active_goal_probe_pilot(
            args.activations,
            args.output,
            model_key=args.model_key,
            selected_layers=tuple(args.layers),
            regularization_grid=tuple(args.regularization_grid),
            seed=args.seed,
            maximum_iterations=args.max_iterations,
            random_control_repeats=args.random_control_repeats,
            progress=lambda message: print(message, flush=True),
        )
        print(f"{args.model_key} active-goal pilot probes complete")
        for layer in summary["layers"]:
            print(
                f"  {layer['representation_name']}: "
                f"{layer['test']['balanced_accuracy']:.2%} balanced accuracy"
            )
        print(f"Results: {args.output / 'results.json'}")
        print(f"Probe weights: {args.output / 'probes.npz'}")
    elif args.command == "compare-active-goal-probe-pilot":
        summary = compare_active_goal_probe_pilot(
            args.input,
            args.summary,
            args.report,
        )
        print("Base/SFT active-goal probe pilot comparison complete")
        for layer in summary["layers"]:
            print(
                f"  {layer['representation_name']}: "
                f"base={layer['base_balanced_accuracy']:.2%}, "
                f"SFT={layer['sft_balanced_accuracy']:.2%}, "
                f"difference={layer['difference']:+.2%}"
            )
        gate = summary["quality_gate"]
        print(
            "  random-control means near chance: "
            f"{gate['random_control_means_near_chance']} "
            f"(maximum mean deviation "
            f"{gate['maximum_random_control_mean_deviation_from_chance']:.2%})"
        )
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "train-active-goal-probe-full-layer":
        summary = train_active_goal_probe_full_layer(
            args.activations,
            args.output,
            args.matched_test,
            model_key=args.model_key,
            layer=args.layer,
            regularization_grid=tuple(args.regularization_grid),
            seed=args.seed,
            maximum_iterations=args.max_iterations,
            random_control_repeats=args.random_control_repeats,
            progress=lambda message: print(message, flush=True),
        )
        print(
            f"{args.model_key} {summary['representation_name']} full probe complete"
        )
        print(
            "  natural test: "
            f"{summary['evaluation']['natural_test']['balanced_accuracy']:.2%}"
        )
        print(
            "  matched test: "
            f"{summary['evaluation']['matched_test']['balanced_accuracy']:.2%}"
        )
        print(f"Results: {args.output / 'results.json'}")
        print(f"Probe weights: {args.output / 'probe.npz'}")
    elif args.command == "compare-active-goal-probe-full":
        summary = compare_active_goal_probe_full(
            args.input,
            args.summary,
            args.report,
        )
        print("Base/SFT active-goal full probe comparison complete")
        print(f"Representations: {summary['representation_count']}")
        best = max(
            summary["layers"],
            key=lambda row: row["matched_test"]["difference"],
        )
        print(
            f"Largest matched-test SFT gain: "
            f"{best['representation_name']} "
            f"({best['matched_test']['difference']:+.2%})"
        )
        gate = summary["quality_gate"]
        print(
            "Random-control means near chance: "
            f"{gate['random_control_means_near_chance']}"
        )
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "analyze-active-goal-probe-full":
        summary = analyze_active_goal_probe_full(
            args.input,
            args.comparison,
            args.test_manifest,
            args.summary,
            args.csv,
            args.report,
            args.plot,
            repetitions=args.bootstrap_repetitions,
            seed=args.seed,
        )
        natural_peak = max(
            summary["layers"],
            key=lambda row: row["natural_test"]["difference"],
        )
        matched_peak = max(
            summary["layers"],
            key=lambda row: row["matched_test"]["difference"],
        )
        print("Full active-goal probe statistical analysis complete")
        print(
            f"  natural-test peak: {natural_peak['representation_name']} "
            f"({natural_peak['natural_test']['difference']:+.2%})"
        )
        print(
            f"  matched-test peak: {matched_peak['representation_name']} "
            f"({matched_peak['matched_test']['difference']:+.2%})"
        )
        print(f"Summary: {args.summary}")
        print(f"CSV: {args.csv}")
        print(f"Readable report: {args.report}")
        print(f"Plot: {args.plot}")
    elif args.command == "prepare-goal-count-probe":
        summary = prepare_goal_count_probe(
            args.input,
            args.index,
            args.active_goal_plan,
            args.output,
            args.summary,
            args.report,
            seed=args.seed,
        )
        print("Goal-count probe plan prepared")
        for name, values in summary["datasets"].items():
            labels = values["labels"]
            print(
                f"  {name}: {values['records']} examples "
                f"({labels.get('zero_goals', 0)} zero, "
                f"{labels.get('one_goal', 0)} one, "
                f"{labels.get('multiple_goals', 0)} multiple)"
            )
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "train-goal-count-probe-layer":
        summary = train_goal_count_probe_layer(
            args.activations,
            args.manifests,
            args.output,
            model_key=args.model_key,
            layer=args.layer,
            regularization_grid=tuple(args.regularization_grid),
            seed=args.seed,
            maximum_iterations=args.max_iterations,
            random_control_repeats=args.random_control_repeats,
            progress=lambda message: print(message, flush=True),
        )
        print(
            f"{args.model_key} {summary['representation_name']} "
            "goal-count probe complete"
        )
        print(
            "  natural test: "
            f"{summary['evaluation']['natural_test']['balanced_accuracy']:.2%}"
        )
        print(
            "  matched test: "
            f"{summary['evaluation']['matched_test']['balanced_accuracy']:.2%}"
        )
        print(f"Results: {args.output / 'results.json'}")
    elif args.command == "compare-goal-count-probes":
        summary = compare_goal_count_probes(args.input, args.summary, args.report)
        print("Base/SFT goal-count probe comparison complete")
        natural_peak = max(
            summary["layers"],
            key=lambda row: row["natural_test"]["difference"],
        )
        matched_peak = max(
            summary["layers"],
            key=lambda row: row["matched_test"]["difference"],
        )
        print(
            f"  natural-test peak: {natural_peak['representation_name']} "
            f"({natural_peak['natural_test']['difference']:+.2%})"
        )
        print(
            f"  matched-test peak: {matched_peak['representation_name']} "
            f"({matched_peak['matched_test']['difference']:+.2%})"
        )
        print(
            "  random-control means near chance: "
            f"{summary['quality_gate']['random_control_means_near_chance']}"
        )
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "analyze-goal-count-probe-full":
        summary = analyze_goal_count_probe_full(
            args.input,
            args.comparison,
            args.test_manifest,
            args.summary,
            args.csv,
            args.report,
            args.plot,
            repetitions=args.bootstrap_repetitions,
            seed=args.seed,
        )
        natural_peak = max(
            summary["layers"],
            key=lambda row: row["natural_test"]["difference"],
        )
        matched_peak = max(
            summary["layers"],
            key=lambda row: row["matched_test"]["difference"],
        )
        print("Full goal-count probe statistical analysis complete")
        print(
            f"  natural-test peak: {natural_peak['representation_name']} "
            f"({natural_peak['natural_test']['difference']:+.2%})"
        )
        print(
            f"  matched-test peak: {matched_peak['representation_name']} "
            f"({matched_peak['matched_test']['difference']:+.2%})"
        )
        print(f"Summary: {args.summary}")
        print(f"CSV: {args.csv}")
        print(f"Readable report: {args.report}")
        print(f"Plot: {args.plot}")
    elif args.command == "prepare-qwen-baseline":
        summary = prepare_baseline_sample(
            args.input,
            args.index,
            args.output,
            args.summary,
            count=args.count,
            seed=args.seed,
        )
        print(
            f"Qwen baseline sample prepared: {summary['counts']['records']} "
            f"validation examples from {summary['counts']['parents']} proofs"
        )
        for source, count in summary["counts"]["source_kinds"].items():
            print(f"  {source}: {count}")
        print(f"Sample: {args.output}")
        print(f"Summary: {args.summary}")
    elif args.command == "generate-qwen-baseline":
        summary = generate_baseline_predictions(
            args.sample,
            args.output,
            model_name=args.model,
            batch_size=args.batch_size,
            max_new_tokens=args.max_new_tokens,
            progress=lambda message: print(message, flush=True),
        )
        print(
            f"Qwen baseline generation complete: {summary['records']} "
            f"predictions ({summary['resumed']} resumed)"
        )
        print(f"Predictions: {args.output}")
    elif args.command == "evaluate-qwen-baseline":
        summary = evaluate_baseline_predictions(
            args.sample,
            args.predictions,
            args.summary,
            args.report,
            purpose=args.purpose,
            title=args.title,
            split=args.split,
            workers=args.workers,
            compute_character_similarity=not args.skip_character_similarity,
        )
        metrics = summary["metrics"]
        print(
            f"Qwen {args.split} evaluation complete: "
            f"{metrics['count']} examples"
        )
        print(f"  exact match: {metrics['exact_match']:.2%}")
        print(f"  valid Infoview format: {metrics['valid_infoview_format']:.2%}")
        print(f"  goal-state accuracy: {metrics['goal_state_correct']:.2%}")
        print(
            f"  diagnostic-state accuracy: "
            f"{metrics['diagnostic_state_correct']:.2%}"
        )
        if metrics["mean_character_similarity"] is not None:
            print(
                f"  mean character similarity: "
                f"{metrics['mean_character_similarity']:.2%}"
            )
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "audit-qwen-predictions":
        summary = audit_predictions(
            args.sample,
            args.predictions,
            args.summary,
            args.cases,
            args.report,
            args.all_cases_report,
            split=args.split,
            title=args.title,
            compute_character_similarity=not args.skip_character_similarity,
        )
        print(
            f"Prediction audit complete: {summary['counts']['records']} total, "
            f"{summary['counts']['non_exact']} non-exact"
        )
        for category, count in summary["categories"].items():
            print(f"  {category}: {count}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
        if args.cases is not None:
            print(f"Machine-readable non-exact cases: {args.cases}")
        if args.all_cases_report is not None:
            print(f"All non-exact cases: {args.all_cases_report}")
    elif args.command == "prepare-qwen-heldout-test":
        summary = prepare_heldout_evaluation(
            args.input,
            args.index,
            args.sample,
            args.shards,
            args.summary,
            parts=args.parts,
        )
        print(
            f"Held-out test prepared: {summary['counts']['records']} examples "
            f"across {summary['partition']['parts']} parts"
        )
        for part, (records, work) in enumerate(
            zip(
                summary["partition"]["records"],
                summary["partition"]["estimated_character_work"],
                strict=True,
            )
        ):
            print(f"  part {part:02d}: {records} records, {work} work units")
        print(f"Sample: {args.sample}")
        print(f"Preparation summary: {args.summary}")
    elif args.command == "merge-qwen-heldout-test":
        summary = merge_heldout_predictions(
            args.sample,
            args.shards,
            args.prediction_parts,
            args.output,
            args.summary,
            args.report,
            parts=args.parts,
            workers=args.workers,
            compute_character_similarity=not args.skip_character_similarity,
            progress=lambda message: print(message, flush=True),
        )
        metrics = summary["metrics"]
        print(f"Held-out test evaluation complete: {metrics['count']} examples")
        print(f"  exact match: {metrics['exact_match']:.2%}")
        print(f"  valid Infoview format: {metrics['valid_infoview_format']:.2%}")
        print(f"  goal-state accuracy: {metrics['goal_state_correct']:.2%}")
        print(f"  exact goal blocks: {metrics['goal_blocks_exact']:.2%}")
        print(
            f"  diagnostic-state accuracy: "
            f"{metrics['diagnostic_state_correct']:.2%}"
        )
        print(
            f"  exact diagnostic blocks: "
            f"{metrics['diagnostic_blocks_exact']:.2%}"
        )
        if metrics["mean_character_similarity"] is not None:
            print(
                f"  mean character similarity: "
                f"{metrics['mean_character_similarity']:.2%}"
            )
        print(f"Predictions: {args.output}")
        print(f"Summary: {args.summary}")
        print(f"Readable report: {args.report}")
    elif args.command == "prepare-qwen-sft-smoke":
        summary = prepare_sft_sample(
            args.input,
            args.index,
            args.output,
            args.output_index,
            args.summary,
            model_name=args.model,
            count=args.count,
            max_sequence_length=args.max_sequence_length,
            seed=args.seed,
        )
        print(
            f"Qwen SFT smoke sample prepared: {summary['counts']['records']} "
            f"training examples from {summary['counts']['parents']} proofs"
        )
        for source, count in summary["counts"]["source_kinds"].items():
            print(f"  {source}: {count}")
        print(
            f"Combined-token range: {summary['combined_tokens']['minimum']}-"
            f"{summary['combined_tokens']['maximum']}"
        )
        print(f"Training file: {args.output}")
        print(f"Separate index: {args.output_index}")
        print(f"Summary: {args.summary}")
    elif args.command == "prepare-qwen-sft-4gpu-stress":
        summary = prepare_sft_stress_sample(
            args.input,
            args.index,
            args.audit,
            args.output,
            args.output_index,
            args.summary,
            count=args.count,
            max_sequence_length=args.max_sequence_length,
        )
        print(
            f"Four-GPU stress sample prepared: {summary['counts']['records']} "
            f"long training examples"
        )
        print(
            f"Combined-token range: {summary['combined_tokens']['minimum']}-"
            f"{summary['combined_tokens']['maximum']}"
        )
        print(f"Training file: {args.output}")
        print(f"Separate index: {args.output_index}")
        print(f"Summary: {args.summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

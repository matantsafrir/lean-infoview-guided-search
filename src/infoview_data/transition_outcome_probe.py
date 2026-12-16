"""Probe frozen model representations for four-way Lean transition outcomes."""

from __future__ import annotations

from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.probe_activations import (
    PROBE_ACTIVATION_SCHEMA_VERSION,
    ActivationRuntime,
    _HuggingFaceActivationRuntime,
    _activation_metadata,
    _validate_existing_shards,
    _write_numpy,
)
from infoview_data.probe_classifiers import (
    DEFAULT_PROBE_CLASSIFIER_SEED,
    DEFAULT_RANDOM_CONTROL_REPEATS,
    DEFAULT_REGULARIZATION_GRID,
    _id_hash,
    _layer_name,
    _load_activation_split,
    _write_npz,
)
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file
from infoview_data.token_audit import format_prompt


TRANSITION_OUTCOME_PROBE_SCHEMA_VERSION = "1.0.0"
OUTCOME_NAMES = ("error", "unchanged", "changed_open", "closed")
OUTCOME_TO_LABEL = {name: index for index, name in enumerate(OUTCOME_NAMES)}
DEFAULT_TRANSITION_RESULTS = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "reprover_original_transition_full"
    / "results.jsonl"
)
DEFAULT_TRANSITION_PROBE_ROOT = (
    PROJECT_ROOT / "data" / "intermediate" / "transition_outcome_probe"
)
DEFAULT_TRANSITION_MANIFEST_ROOT = DEFAULT_TRANSITION_PROBE_ROOT / "manifests"
DEFAULT_TRANSITION_ACTIVATION_ROOT = DEFAULT_TRANSITION_PROBE_ROOT / "activations"
DEFAULT_TRANSITION_PROBE_OUTPUT = DEFAULT_TRANSITION_PROBE_ROOT / "probes"
DEFAULT_TRANSITION_PLAN_SUMMARY = DEFAULT_TRANSITION_PROBE_ROOT / "plan_summary.json"
DEFAULT_TRANSITION_ACTIVATION_VALIDATION = (
    DEFAULT_TRANSITION_PROBE_ROOT / "activation_validation.json"
)
DEFAULT_TRANSITION_COMPARISON = DEFAULT_TRANSITION_PROBE_OUTPUT / "comparison.json"
DEFAULT_TRANSITION_PLAN_REPORT = (
    PROJECT_ROOT / "reports" / "transition_outcome_probe_plan.md"
)
DEFAULT_TRANSITION_ACTIVATION_REPORT = (
    PROJECT_ROOT / "reports" / "transition_outcome_probe_activations.md"
)
DEFAULT_TRANSITION_RESULTS_REPORT = (
    PROJECT_ROOT / "reports" / "transition_outcome_probe_results.md"
)
DEFAULT_TOKENIZER = "Qwen/Qwen2.5-Coder-3B"
DEFAULT_CONTROL_MEAN_TOLERANCE = 0.05


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    _atomic_write_text(
        path.expanduser().resolve(),
        "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
            for row in rows
        ),
    )


def _input_sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _default_token_lengths(prompts: list[str], tokenizer_name: str) -> list[int]:
    try:
        from transformers import AutoTokenizer
    except ImportError as error:
        raise RuntimeError(
            "Install probe dependencies with `pip install -e '.[probe]'`"
        ) from error
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_name)
    lengths: list[int] = []
    for start in range(0, len(prompts), 256):
        encoded = tokenizer(
            prompts[start : start + 256],
            add_special_tokens=False,
            truncation=False,
        )
        lengths.extend(len(values) for values in encoded["input_ids"])
    return lengths


def _split_counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "records": len(rows),
        "proofs": len({row["parent_id"] for row in rows}),
        "locations": len({row["checkpoint_id"] for row in rows}),
        "labels": dict(Counter(row["label_name"] for row in rows)),
        "minimum_prompt_tokens": min(row["prompt_tokens"] for row in rows),
        "maximum_prompt_tokens": max(row["prompt_tokens"] for row in rows),
    }


def _render_plan(summary: dict[str, Any]) -> str:
    lines = [
        "# Four-way transition-outcome probe plan",
        "",
        "The frozen base and SFT models receive only the attempted Lean code. "
        "A linear classifier at each layer predicts Lean's verified outcome.",
        "",
        "| Split | Transitions | Proofs | Error | Unchanged | Changed/open | Closed |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for split in ("train", "validation", "test"):
        values = summary["splits"][split]
        labels = values["labels"]
        lines.append(
            f"| {split.title()} | {values['records']:,} | {values['proofs']:,} | "
            f"{labels.get('error', 0):,} | {labels.get('unchanged', 0):,} | "
            f"{labels.get('changed_open', 0):,} | {labels.get('closed', 0):,} |"
        )
    lines.extend(
        [
            "",
            "The natural proof-level split is preserved. Class-weighted training "
            "uses every example; no class is duplicated or discarded.",
            "",
            "## Known limitation",
            "",
            f"Only **{summary['splits']['test']['labels'].get('unchanged', 0)}** "
            "test transitions are unchanged. Its per-class recall is therefore "
            "descriptive and unstable, not a precise estimate.",
        ]
    )
    return "\n".join(lines) + "\n"


def prepare_transition_outcome_probe(
    results_file: Path = DEFAULT_TRANSITION_RESULTS,
    output_directory: Path = DEFAULT_TRANSITION_MANIFEST_ROOT,
    summary_file: Path = DEFAULT_TRANSITION_PLAN_SUMMARY,
    report_file: Path = DEFAULT_TRANSITION_PLAN_REPORT,
    *,
    tokenizer_name: str = DEFAULT_TOKENIZER,
    token_length_fn: Callable[[list[str]], list[int]] | None = None,
) -> dict[str, Any]:
    """Freeze manifests for the verified four-way transition dataset."""
    results_file = results_file.expanduser().resolve()
    results = list(_jsonl(results_file))
    if not results:
        raise ValueError("Transition result file is empty")
    proposal_ids = [row.get("proposal_id") for row in results]
    if any(not isinstance(value, str) for value in proposal_ids):
        raise ValueError("Every transition needs a string proposal_id")
    if len(set(proposal_ids)) != len(proposal_ids):
        raise ValueError("Transition proposal IDs are not unique")

    prompts = []
    for row in results:
        code = row.get("attempted_code")
        if not isinstance(code, str) or not code:
            raise ValueError(f"Missing attempted code for {row.get('proposal_id')}")
        if row.get("system_error") is not None:
            raise ValueError(f"System error in transition {row['proposal_id']}")
        label_name = row.get("outcome", {}).get("outcome_label")
        if label_name not in OUTCOME_TO_LABEL:
            raise ValueError(f"Unknown transition outcome {label_name!r}")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError(f"Unknown transition split {row.get('split')!r}")
        if not isinstance(row.get("attempted_source_sha256"), str):
            raise ValueError(
                f"Missing verified-source hash for {row['proposal_id']}"
            )
        prompts.append(format_prompt(code))

    measure = token_length_fn or (
        lambda values: _default_token_lengths(values, tokenizer_name)
    )
    prompt_lengths = measure(prompts)
    if len(prompt_lengths) != len(results):
        raise ValueError("Tokenizer returned the wrong number of prompt lengths")

    split_rows: dict[str, list[dict[str, Any]]] = {
        "train": [],
        "validation": [],
        "test": [],
    }
    parent_splits: dict[str, str] = {}
    checkpoint_counts: Counter[str] = Counter()
    for row_index, (result, prompt_tokens) in enumerate(
        zip(results, prompt_lengths, strict=True)
    ):
        if not isinstance(prompt_tokens, int) or prompt_tokens <= 0:
            raise ValueError("Every prompt length must be a positive integer")
        split = result["split"]
        parent_id = result.get("parent_id")
        checkpoint_id = result.get("checkpoint_id")
        if not isinstance(parent_id, str) or not isinstance(checkpoint_id, str):
            raise ValueError("Every transition needs parent and checkpoint IDs")
        if parent_id in parent_splits and parent_splits[parent_id] != split:
            raise ValueError(f"Proof parent crosses splits: {parent_id}")
        parent_splits[parent_id] = split
        checkpoint_counts[checkpoint_id] += 1
        label_name = result["outcome"]["outcome_label"]
        split_rows[split].append(
            {
                "schema_version": TRANSITION_OUTCOME_PROBE_SCHEMA_VERSION,
                "example_id": result["proposal_id"],
                "parent_id": parent_id,
                "checkpoint_id": checkpoint_id,
                "split": split,
                "row_index": row_index,
                "source_kind": result.get("candidate_source", "reprover"),
                "phase": result.get("phase"),
                "rank": result.get("rank"),
                "tactic": result.get("tactic"),
                # The model consumes this normalized code string. Lean's
                # separately stored source hash covers the exact source bytes
                # used by the incremental evaluator and need not be identical.
                "input_sha256": _input_sha256(result["attempted_code"]),
                "verified_source_sha256": result["attempted_source_sha256"],
                "prompt_tokens": prompt_tokens,
                "label": OUTCOME_TO_LABEL[label_name],
                "label_name": label_name,
            }
        )

    for split, rows in split_rows.items():
        if set(row["label_name"] for row in rows) != set(OUTCOME_NAMES):
            raise ValueError(f"Every outcome must be present in {split}")
    if set(checkpoint_counts.values()) != {5}:
        raise ValueError("Expected exactly five proposals per proof location")

    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    artifacts = {}
    for split, rows in split_rows.items():
        path = output_directory / f"{split}_manifest.jsonl"
        _write_jsonl(path, rows)
        artifacts[split] = {"path": str(path), "sha256": _sha256_file(path)}
    summary = {
        "schema_version": TRANSITION_OUTCOME_PROBE_SCHEMA_VERSION,
        "state": "complete",
        "research_question": (
            "At which layers can a linear classifier predict whether an attempted "
            "Lean tactic errors, leaves the state unchanged, changes open goals, "
            "or closes the proof, and how does this differ after SFT?"
        ),
        "model_input": "attempted Lean code only",
        "labels": {str(index): name for index, name in enumerate(OUTCOME_NAMES)},
        "tokenizer": tokenizer_name,
        "splits": {split: _split_counts(rows) for split, rows in split_rows.items()},
        "quality_gate": {
            "all_results_used": sum(len(rows) for rows in split_rows.values())
            == len(results),
            "proof_disjoint_splits": True,
            "all_four_classes_present_in_each_split": True,
            "exactly_five_proposals_per_location": True,
            "system_errors": 0,
        },
        "known_limitations": {
            "unchanged_test_examples": _split_counts(split_rows["test"])[
                "labels"
            ].get("unchanged", 0),
            "interpretation": (
                "unchanged-class test recall is unstable because its support is tiny"
            ),
        },
        "artifacts": {
            "results": {
                "path": str(results_file),
                "sha256": _sha256_file(results_file),
            },
            "manifests": artifacts,
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_plan(summary))
    return summary


def _load_transition_inputs(
    manifest_file: Path, results_file: Path
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    manifest_file = manifest_file.expanduser().resolve()
    results_file = results_file.expanduser().resolve()
    manifest = list(_jsonl(manifest_file))
    if not manifest:
        raise ValueError("Transition activation manifest is empty")
    splits = {row.get("split") for row in manifest}
    if len(splits) != 1 or next(iter(splits)) not in {"train", "validation", "test"}:
        raise ValueError("Transition manifest must contain exactly one known split")
    split = next(iter(splits))
    by_id = {row.get("example_id"): row for row in manifest}
    if len(by_id) != len(manifest) or None in by_id:
        raise ValueError("Transition manifest has duplicate or missing example IDs")
    results = {}
    for result in _jsonl(results_file):
        proposal_id = result.get("proposal_id")
        if proposal_id in by_id:
            results[proposal_id] = result
    if set(results) != set(by_id):
        raise ValueError("Transition manifest is not fully covered by results")

    selected = []
    for manifest_row in manifest:
        result = results[manifest_row["example_id"]]
        label_name = result.get("outcome", {}).get("outcome_label")
        checks = {
            "parent_id": result.get("parent_id"),
            "checkpoint_id": result.get("checkpoint_id"),
            "split": result.get("split"),
            "label": OUTCOME_TO_LABEL.get(label_name),
            "label_name": label_name,
            "verified_source_sha256": result.get("attempted_source_sha256"),
        }
        for field, value in checks.items():
            if manifest_row.get(field) != value:
                raise ValueError(
                    f"Transition {field} mismatch for {manifest_row['example_id']}"
                )
        code = result.get("attempted_code")
        if not isinstance(code, str) or _input_sha256(code) != manifest_row["input_sha256"]:
            raise ValueError(
                f"Transition input hash mismatch for {manifest_row['example_id']}"
            )
        selected.append({"manifest": manifest_row, "prompt": format_prompt(code)})
    selected.sort(
        key=lambda item: (
            item["manifest"]["prompt_tokens"],
            item["manifest"]["example_id"],
        )
    )
    return selected, {
        "split": split,
        "manifest_sha256": _sha256_file(manifest_file),
        "results_sha256": _sha256_file(results_file),
    }


def extract_transition_outcome_activations(
    manifest_file: Path,
    output_directory: Path,
    *,
    model_name: str,
    model_key: str,
    results_file: Path = DEFAULT_TRANSITION_RESULTS,
    batch_size: int = 8,
    shard_size: int = 256,
    device: str = "cuda",
    runtime_factory: Callable[[str, str], ActivationRuntime] | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Extract all final-token representations for attempted Lean code."""
    if batch_size <= 0 or shard_size <= 0:
        raise ValueError("Batch and shard sizes must be positive")
    selected, source = _load_transition_inputs(manifest_file, results_file)
    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    state_file = output_directory / "state.json"
    signature = {
        "manifest_sha256": source["manifest_sha256"],
        "results_sha256": source["results_sha256"],
        "model_key": model_key,
        "requested_model": model_name,
        "expected_records": len(selected),
        "order": "prompt_tokens_then_example_id",
        "position": "final_nonpadding_prompt_token",
        "input": "attempted_lean_code",
    }
    state = None
    if state_file.is_file():
        state = json.loads(state_file.read_text(encoding="utf-8"))
        for key, expected in signature.items():
            if state.get("signature", {}).get(key) != expected:
                raise ValueError(f"Existing activation state differs on {key}")
        _validate_existing_shards(output_directory, state)
        if state.get("state") == "complete":
            return state

    runtime = (runtime_factory or _HuggingFaceActivationRuntime)(model_name, device)
    model_metadata = runtime.metadata
    if state is None:
        state = {
            "schema_version": PROBE_ACTIVATION_SCHEMA_VERSION,
            "state": "in_progress",
            "signature": signature,
            "source": source,
            "model": model_metadata,
            "completed_records": 0,
            "shards": [],
        }
        _atomic_write_json(state_file, state)
    elif state.get("model") != model_metadata:
        raise ValueError("Existing activation state uses different model metadata")

    import numpy as np

    completed = state["completed_records"]
    while completed < len(selected):
        end = min(completed + shard_size, len(selected))
        chunk = selected[completed:end]
        batches = []
        observed_lengths = []
        for offset in range(0, len(chunk), batch_size):
            batch = chunk[offset : offset + batch_size]
            activations, lengths = runtime.extract([item["prompt"] for item in batch])
            array = np.asarray(activations)
            expected_shape = (
                len(batch),
                model_metadata["representation_count"],
                model_metadata["hidden_size"],
            )
            if array.shape != expected_shape:
                raise ValueError(
                    f"Activation batch has shape {array.shape}, expected {expected_shape}"
                )
            if array.dtype != np.float16:
                array = array.astype(np.float16)
            if len(lengths) != len(batch):
                raise ValueError("Runtime returned the wrong token-length count")
            for item, observed in zip(batch, lengths, strict=True):
                expected = item["manifest"]["prompt_tokens"]
                if int(observed) != expected:
                    raise ValueError(
                        f"Tokenizer length mismatch for "
                        f"{item['manifest']['example_id']}: "
                        f"manifest={expected}, runtime={observed}"
                    )
            batches.append(array)
            observed_lengths.extend(int(value) for value in lengths)
        shard_array = np.concatenate(batches, axis=0)
        shard_number = len(state["shards"])
        activation_name = f"shard-{shard_number:05d}.npy"
        metadata_name = f"shard-{shard_number:05d}.jsonl"
        activation_file = output_directory / activation_name
        metadata_file = output_directory / metadata_name
        _write_numpy(activation_file, shard_array)
        metadata_rows = [
            {
                **item["manifest"],
                "activation_row": row,
                "activation_shard": shard_number,
            }
            for row, item in enumerate(chunk)
        ]
        _write_jsonl(metadata_file, metadata_rows)
        state["shards"].append(
            {
                "shard": shard_number,
                "start": completed,
                "end": end,
                "records": len(chunk),
                "shape": list(shard_array.shape),
                "dtype": str(shard_array.dtype),
                "minimum_prompt_tokens": min(observed_lengths),
                "maximum_prompt_tokens": max(observed_lengths),
                "activations_file": activation_name,
                "activations_sha256": _sha256_file(activation_file),
                "metadata_file": metadata_name,
                "metadata_sha256": _sha256_file(metadata_file),
            }
        )
        completed = end
        state["completed_records"] = completed
        _atomic_write_json(state_file, state)
        if progress is not None:
            progress(
                f"{model_key} {source['split']}: extracted "
                f"{completed}/{len(selected)} examples"
            )
    state["state"] = "complete"
    state["activation_shape"] = [
        len(selected),
        model_metadata["representation_count"],
        model_metadata["hidden_size"],
    ]
    _atomic_write_json(state_file, state)
    return state


def _render_activation_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Four-way transition-outcome activation validation",
        "",
        "Both frozen models processed the same attempted Lean code.",
        "",
        "| Split | Examples per model | Representations | Hidden size |",
        "|---|---:|---:|---:|",
    ]
    for split, values in summary["splits"].items():
        lines.append(
            f"| {split.title()} | {values['records']:,} | "
            f"{values['representation_count']} | {values['hidden_size']:,} |"
        )
    lines.extend(
        [
            "",
            "Every extraction is complete, and base/SFT example order, labels, "
            "input hashes, and representation shapes are identical.",
        ]
    )
    return "\n".join(lines) + "\n"


def validate_transition_outcome_activations(
    activation_root: Path = DEFAULT_TRANSITION_ACTIVATION_ROOT,
    summary_file: Path = DEFAULT_TRANSITION_ACTIVATION_VALIDATION,
    report_file: Path = DEFAULT_TRANSITION_ACTIVATION_REPORT,
) -> dict[str, Any]:
    """Validate complete and aligned base/SFT transition activations."""
    activation_root = activation_root.expanduser().resolve()
    checks = {
        "all_complete": True,
        "example_order_identical": True,
        "labels_identical": True,
        "input_hashes_identical": True,
        "shapes_compatible": True,
    }
    split_summaries = {}
    artifacts = {}
    for split in ("train", "validation", "test"):
        states = {}
        metadata = {}
        artifacts[split] = {}
        for model_key in ("base", "sft"):
            directory = activation_root / model_key / split
            state_file = directory / "state.json"
            if not state_file.is_file():
                raise ValueError(f"Missing activation state: {state_file}")
            state = json.loads(state_file.read_text(encoding="utf-8"))
            states[model_key] = state
            checks["all_complete"] &= state.get("state") == "complete"
            metadata[model_key] = _activation_metadata(directory, state)
            artifacts[split][model_key] = {
                "state": str(state_file),
                "sha256": _sha256_file(state_file),
            }
        base_rows = metadata["base"]
        sft_rows = metadata["sft"]
        checks["example_order_identical"] &= [
            row["example_id"] for row in base_rows
        ] == [row["example_id"] for row in sft_rows]
        checks["labels_identical"] &= [row["label"] for row in base_rows] == [
            row["label"] for row in sft_rows
        ]
        checks["input_hashes_identical"] &= [
            row["input_sha256"] for row in base_rows
        ] == [row["input_sha256"] for row in sft_rows]
        base_shape = states["base"].get("activation_shape")
        sft_shape = states["sft"].get("activation_shape")
        checks["shapes_compatible"] &= base_shape == sft_shape
        split_summaries[split] = {
            "records": len(base_rows),
            "representation_count": base_shape[1],
            "hidden_size": base_shape[2],
            "labels": dict(Counter(row["label_name"] for row in base_rows)),
        }
    if not all(checks.values()):
        failed = [name for name, passed in checks.items() if not passed]
        raise ValueError(f"Transition activation validation failed: {', '.join(failed)}")
    summary = {
        "schema_version": PROBE_ACTIVATION_SCHEMA_VERSION,
        "state": "complete",
        "experiment": "four_way_transition_outcome",
        "splits": split_summaries,
        "quality_gate": checks,
        "artifacts": artifacts,
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(
        report_file.expanduser().resolve(), _render_activation_report(summary)
    )
    return summary


def _align_manifest(
    manifest_file: Path, metadata: list[dict[str, Any]]
) -> tuple[Any, list[str]]:
    import numpy as np

    manifest = list(_jsonl(manifest_file))
    by_id = {row["example_id"]: row for row in manifest}
    if len(by_id) != len(manifest):
        raise ValueError(f"Duplicate IDs in {manifest_file}")
    if set(by_id) != {row["example_id"] for row in metadata}:
        raise ValueError(f"Manifest coverage differs from activations: {manifest_file}")
    labels = []
    parents = []
    for activation_row in metadata:
        row = by_id[activation_row["example_id"]]
        for field in (
            "parent_id",
            "checkpoint_id",
            "split",
            "input_sha256",
            "verified_source_sha256",
            "prompt_tokens",
            "label",
            "label_name",
        ):
            if row.get(field) != activation_row.get(field):
                raise ValueError(f"{field} mismatch for {row['example_id']}")
        labels.append(row["label"])
        parents.append(row["parent_id"])
    return np.asarray(labels, dtype=np.int64), parents


def _multiclass_metrics(reference: Any, prediction: Any) -> dict[str, Any]:
    from sklearn.metrics import (
        accuracy_score,
        balanced_accuracy_score,
        confusion_matrix,
        f1_score,
    )

    labels = list(range(len(OUTCOME_NAMES)))
    matrix = confusion_matrix(reference, prediction, labels=labels)
    support = matrix.sum(axis=1)
    recalls = [
        float(matrix[index, index] / support[index]) if support[index] else 0.0
        for index in labels
    ]
    return {
        "count": int(len(reference)),
        "accuracy": round(float(accuracy_score(reference, prediction)), 6),
        "balanced_accuracy": round(
            float(balanced_accuracy_score(reference, prediction)), 6
        ),
        "macro_f1": round(
            float(f1_score(reference, prediction, labels=labels, average="macro")),
            6,
        ),
        "support_by_class": {
            OUTCOME_NAMES[index]: int(support[index]) for index in labels
        },
        "recall_by_class": {
            OUTCOME_NAMES[index]: round(recalls[index], 6) for index in labels
        },
        "confusion_matrix": matrix.astype(int).tolist(),
    }


def _decorrelated_labels(reference: Any, rng: Any) -> Any:
    """Preserve label rates while making random labels independent of true class."""
    import numpy as np

    reference = np.asarray(reference, dtype=np.int64)
    class_count = len(OUTCOME_NAMES)
    if set(np.unique(reference)) != set(range(class_count)):
        raise ValueError("Random controls require all four outcome classes")
    rates = np.bincount(reference, minlength=class_count) / len(reference)
    randomized = np.empty(len(reference), dtype=np.int64)
    for true_class in range(class_count):
        indexes = np.flatnonzero(reference == true_class)
        expected = rates * len(indexes)
        counts = np.floor(expected).astype(int)
        remainder = len(indexes) - int(counts.sum())
        order = np.argsort(-(expected - counts))
        counts[order[:remainder]] += 1
        shuffled = rng.permutation(indexes)
        start = 0
        for random_class, count in enumerate(counts):
            randomized[shuffled[start : start + count]] = random_class
            start += count
    return randomized


def _control_summary(reference: Any, predictions: list[Any]) -> dict[str, Any]:
    import numpy as np

    scores = [
        _multiclass_metrics(reference, prediction)["balanced_accuracy"]
        for prediction in predictions
    ]
    return {
        "method": "random labels decorrelated from each true outcome class",
        "repeats": len(scores),
        "chance_balanced_accuracy": 0.25,
        "balanced_accuracies": scores,
        "mean_balanced_accuracy": round(float(np.mean(scores)), 6),
        "standard_deviation": round(float(np.std(scores)), 6),
        "minimum_balanced_accuracy": round(min(scores), 6),
        "maximum_balanced_accuracy": round(max(scores), 6),
    }


def train_transition_outcome_probe_layer(
    activation_directory: Path,
    manifest_directory: Path,
    output_directory: Path,
    *,
    model_key: str,
    layer: int,
    regularization_grid: tuple[float, ...] = DEFAULT_REGULARIZATION_GRID,
    seed: int = DEFAULT_PROBE_CLASSIFIER_SEED,
    maximum_iterations: int = 2_000,
    random_control_repeats: int = DEFAULT_RANDOM_CONTROL_REPEATS,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Train one class-weighted four-way transition-outcome probe."""
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
    except ImportError as error:
        raise RuntimeError(
            "Install probe dependencies with `pip install -e '.[probe]'`"
        ) from error
    if layer < 0 or maximum_iterations <= 0 or random_control_repeats <= 0:
        raise ValueError("Layer, iterations, and controls must be positive")
    if not regularization_grid or any(value <= 0 for value in regularization_grid):
        raise ValueError("Every inverse-regularization value must be positive")
    regularization_grid = tuple(sorted(set(regularization_grid)))

    split_values = {}
    split_metadata = {}
    split_states = {}
    split_labels = {}
    split_parents = {}
    for split in ("train", "validation", "test"):
        values, metadata, state = _load_activation_split(
            activation_directory / split, (layer,)
        )
        if state["signature"]["model_key"] != model_key:
            raise ValueError(f"{split} activations use another model key")
        labels, parents = _align_manifest(
            manifest_directory / f"{split}_manifest.jsonl", metadata
        )
        if set(np.unique(labels)) != set(range(len(OUTCOME_NAMES))):
            raise ValueError(f"All four outcomes must be present in {split}")
        split_values[split] = values[:, 0, :].astype(np.float32)
        split_metadata[split] = metadata
        split_states[split] = state
        split_labels[split] = labels
        split_parents[split] = parents

    train_x = split_values["train"]
    validation_x = split_values["validation"]
    test_x = split_values["test"]
    train_y = split_labels["train"]
    validation_y = split_labels["validation"]
    test_y = split_labels["test"]

    selection_scaler = StandardScaler().fit(train_x)
    scaled_train = selection_scaler.transform(train_x)
    scaled_validation = selection_scaler.transform(validation_x)
    validation_scores = {}
    validation_iterations = {}
    for inverse_regularization in regularization_grid:
        classifier = LogisticRegression(
            C=inverse_regularization,
            solver="lbfgs",
            class_weight="balanced",
            max_iter=maximum_iterations,
            random_state=seed,
        )
        classifier.fit(scaled_train, train_y)
        prediction = classifier.predict(scaled_validation)
        validation_scores[inverse_regularization] = _multiclass_metrics(
            validation_y, prediction
        )["balanced_accuracy"]
        validation_iterations[inverse_regularization] = int(classifier.n_iter_[0])
    selected_c = max(
        regularization_grid,
        key=lambda value: (validation_scores[value], -value),
    )

    combined_x = np.concatenate((train_x, validation_x), axis=0)
    combined_y = np.concatenate((train_y, validation_y), axis=0)
    scaler = StandardScaler().fit(combined_x)
    scaled_combined = scaler.transform(combined_x)
    scaled_test = scaler.transform(test_x)
    classifier = LogisticRegression(
        C=selected_c,
        solver="lbfgs",
        class_weight="balanced",
        max_iter=maximum_iterations,
        random_state=seed,
    )
    classifier.fit(scaled_combined, combined_y)
    test_prediction = classifier.predict(scaled_test)

    rng = np.random.default_rng(seed)
    control_predictions = []
    control_iterations = []
    for _ in range(random_control_repeats):
        labels = _decorrelated_labels(combined_y, rng)
        control = LogisticRegression(
            C=selected_c,
            solver="lbfgs",
            class_weight="balanced",
            max_iter=maximum_iterations,
            random_state=seed,
        )
        control.fit(scaled_combined, labels)
        control_predictions.append(control.predict(scaled_test))
        control_iterations.append(int(control.n_iter_[0]))

    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    weights_file = output_directory / "probe.npz"
    _write_npz(
        weights_file,
        representation_index=np.asarray(layer, dtype=np.int64),
        coefficients=classifier.coef_.astype(np.float32),
        intercepts=classifier.intercept_.astype(np.float32),
        scaler_mean=scaler.mean_.astype(np.float32),
        scaler_scale=scaler.scale_.astype(np.float32),
        selected_inverse_regularization=np.asarray(selected_c),
        test_labels=test_y.astype(np.int8),
        test_predictions=test_prediction.astype(np.int8),
    )
    evaluation = _multiclass_metrics(test_y, test_prediction)
    summary = {
        "schema_version": TRANSITION_OUTCOME_PROBE_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "four_way_transition_outcome_linear_probe",
        "model_key": model_key,
        "model": split_states["train"]["model"],
        "representation_index": layer,
        "representation_name": _layer_name(layer),
        "regularization_selection": {
            "selected_inverse_strength_C": selected_c,
            "validation_balanced_accuracy_by_C": {
                str(value): score for value, score in validation_scores.items()
            },
            "iterations_by_C": {
                str(value): value_iterations
                for value, value_iterations in validation_iterations.items()
            },
        },
        "evaluation": {
            "natural_test": evaluation,
            "random_controls_natural_test": _control_summary(
                test_y, control_predictions
            ),
        },
        "counts": {
            split: len(split_labels[split])
            for split in ("train", "validation", "test")
        }
        | {
            f"{split}_proofs": len(set(split_parents[split]))
            for split in ("train", "validation", "test")
        },
        "fit": {
            "final_iterations": int(classifier.n_iter_[0]),
            "random_control_iterations": control_iterations,
            "class_weight": "balanced",
            "final_training_data": "train_plus_validation",
        },
        "artifacts": {
            f"{split}_ids_sha256": _id_hash(
                [row["example_id"] for row in split_metadata[split]]
            )
            for split in ("train", "validation", "test")
        }
        | {
            "weights": str(weights_file),
            "weights_sha256": _sha256_file(weights_file),
        },
    }
    _atomic_write_json(output_directory / "results.json", summary)
    if progress is not None:
        progress(
            f"{model_key} {_layer_name(layer)}: test balanced accuracy "
            f"{evaluation['balanced_accuracy']:.2%}"
        )
    return summary


def _percent(value: float) -> str:
    return f"{value:.1%}"


def _render_results(summary: dict[str, Any]) -> str:
    lines = [
        "# Four-way Lean transition-outcome linear probes",
        "",
        "The classifier distinguishes `error`, `unchanged`, `changed_open`, and "
        "`closed` from attempted Lean code. Balanced-accuracy chance is 25%.",
        "",
        "| Representation | Base | SFT | SFT - base |",
        "|---|---:|---:|---:|",
    ]
    for row in summary["layers"]:
        lines.append(
            f"| {row['representation_name']} | "
            f"{_percent(row['base_balanced_accuracy'])} | "
            f"{_percent(row['sft_balanced_accuracy'])} | "
            f"{row['difference']:+.1%} |"
        )
    peak = summary["peak_sft_gain"]
    best = summary["best_sft_layer"]
    lines.extend(
        [
            "",
            f"Largest SFT gain: **{peak['representation_name']}** "
            f"({peak['difference']:+.1%}).",
            f"Best SFT balanced accuracy: **{best['representation_name']}** "
            f"({_percent(best['sft_balanced_accuracy'])}).",
            "",
            "## Per-class recall at the best SFT layer",
            "",
            "| Outcome | Base | SFT | Test examples |",
            "|---|---:|---:|---:|",
        ]
    )
    for name in OUTCOME_NAMES:
        lines.append(
            f"| {name} | {_percent(best['base_recall_by_class'][name])} | "
            f"{_percent(best['sft_recall_by_class'][name])} | "
            f"{best['test_support_by_class'][name]:,} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation safeguards",
            "",
            "- The language models were frozen.",
            "- Base and SFT classifiers used identical attempted code and labels.",
            "- Hyperparameters were selected on validation data; test data was "
            "used only for final evaluation.",
            "- Class-weighted training retained every natural transition.",
            f"- Random-control means near 25% chance: "
            f"**{summary['quality_gate']['random_control_means_near_chance']}**.",
            "",
            "## Limitation",
            "",
            f"The test set has only **{summary['test_support']['unchanged']}** "
            "unchanged transitions. Unchanged recall can therefore swing sharply "
            "with one example and should not be treated as a stable estimate.",
        ]
    )
    return "\n".join(lines) + "\n"


def compare_transition_outcome_probes(
    probe_root: Path = DEFAULT_TRANSITION_PROBE_OUTPUT,
    summary_file: Path = DEFAULT_TRANSITION_COMPARISON,
    report_file: Path = DEFAULT_TRANSITION_RESULTS_REPORT,
) -> dict[str, Any]:
    """Validate and compare all base/SFT transition-outcome probes."""
    probe_root = probe_root.expanduser().resolve()
    first_path = probe_root / "base" / "layer-00" / "results.json"
    if not first_path.is_file():
        raise ValueError(f"Missing transition probe result: {first_path}")
    first = json.loads(first_path.read_text(encoding="utf-8"))
    representation_count = int(first["model"]["representation_count"])
    results: dict[str, dict[int, dict[str, Any]]] = {"base": {}, "sft": {}}
    for model_key in ("base", "sft"):
        for layer in range(representation_count):
            path = probe_root / model_key / f"layer-{layer:02d}" / "results.json"
            if not path.is_file():
                raise ValueError(f"Missing transition probe result: {path}")
            result = json.loads(path.read_text(encoding="utf-8"))
            if result.get("state") != "complete" or result.get("model_key") != model_key:
                raise ValueError(f"Invalid transition probe result: {path}")
            if result.get("representation_index") != layer:
                raise ValueError(f"Wrong transition representation: {path}")
            results[model_key][layer] = result

    reference = results["base"][0]
    layers = []
    control_means = []
    for layer in range(representation_count):
        base = results["base"][layer]
        sft = results["sft"][layer]
        if base["counts"] != reference["counts"] or sft["counts"] != reference["counts"]:
            raise ValueError("Transition probe counts differ")
        for split in ("train", "validation", "test"):
            key = f"{split}_ids_sha256"
            if base["artifacts"][key] != reference["artifacts"][key]:
                raise ValueError("Base transition probe examples differ by layer")
            if sft["artifacts"][key] != reference["artifacts"][key]:
                raise ValueError("Base/SFT transition probe examples differ")
        base_eval = base["evaluation"]["natural_test"]
        sft_eval = sft["evaluation"]["natural_test"]
        layers.append(
            {
                "representation_index": layer,
                "representation_name": _layer_name(layer),
                "base_balanced_accuracy": base_eval["balanced_accuracy"],
                "sft_balanced_accuracy": sft_eval["balanced_accuracy"],
                "difference": round(
                    sft_eval["balanced_accuracy"] - base_eval["balanced_accuracy"],
                    6,
                ),
                "base_accuracy": base_eval["accuracy"],
                "sft_accuracy": sft_eval["accuracy"],
                "base_macro_f1": base_eval["macro_f1"],
                "sft_macro_f1": sft_eval["macro_f1"],
                "base_recall_by_class": base_eval["recall_by_class"],
                "sft_recall_by_class": sft_eval["recall_by_class"],
                "test_support_by_class": base_eval["support_by_class"],
                "base_confusion_matrix": base_eval["confusion_matrix"],
                "sft_confusion_matrix": sft_eval["confusion_matrix"],
            }
        )
        for result in (base, sft):
            control_means.append(
                result["evaluation"]["random_controls_natural_test"][
                    "mean_balanced_accuracy"
                ]
            )
    maximum_deviation = max(abs(value - 0.25) for value in control_means)
    peak = max(layers, key=lambda row: row["difference"])
    best = max(layers, key=lambda row: row["sft_balanced_accuracy"])
    summary = {
        "schema_version": TRANSITION_OUTCOME_PROBE_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "base_vs_sft_four_way_transition_outcome_probe",
        "representation_count": representation_count,
        "counts": reference["counts"],
        "test_support": best["test_support_by_class"],
        "layers": layers,
        "peak_sft_gain": peak,
        "best_sft_layer": best,
        "quality_gate": {
            "all_representations_present": True,
            "same_examples": True,
            "chance_balanced_accuracy": 0.25,
            "maximum_random_control_mean_deviation": round(maximum_deviation, 6),
            "random_control_means_near_chance": (
                maximum_deviation <= DEFAULT_CONTROL_MEAN_TOLERANCE
            ),
        },
        "known_limitations": {
            "unchanged_test_examples": best["test_support_by_class"]["unchanged"],
            "unchanged_recall_is_unstable": True,
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_results(summary))
    return summary


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("prepare")
    prepare.add_argument("--results", type=Path, default=DEFAULT_TRANSITION_RESULTS)
    prepare.add_argument("--output", type=Path, default=DEFAULT_TRANSITION_MANIFEST_ROOT)
    prepare.add_argument("--summary", type=Path, default=DEFAULT_TRANSITION_PLAN_SUMMARY)
    prepare.add_argument("--report", type=Path, default=DEFAULT_TRANSITION_PLAN_REPORT)
    prepare.add_argument("--tokenizer", default=DEFAULT_TOKENIZER)

    extract = subparsers.add_parser("extract")
    extract.add_argument("--manifest", type=Path, required=True)
    extract.add_argument("--output", type=Path, required=True)
    extract.add_argument("--results", type=Path, default=DEFAULT_TRANSITION_RESULTS)
    extract.add_argument("--model", required=True)
    extract.add_argument("--model-key", required=True)
    extract.add_argument("--batch-size", type=int, default=8)
    extract.add_argument("--shard-size", type=int, default=256)
    extract.add_argument("--device", choices=("cuda", "cpu"), default="cuda")

    validate = subparsers.add_parser("validate")
    validate.add_argument("--input", type=Path, default=DEFAULT_TRANSITION_ACTIVATION_ROOT)
    validate.add_argument("--summary", type=Path, default=DEFAULT_TRANSITION_ACTIVATION_VALIDATION)
    validate.add_argument("--report", type=Path, default=DEFAULT_TRANSITION_ACTIVATION_REPORT)

    train = subparsers.add_parser("train-layer")
    train.add_argument("--activations", type=Path, required=True)
    train.add_argument("--manifests", type=Path, default=DEFAULT_TRANSITION_MANIFEST_ROOT)
    train.add_argument("--output", type=Path, required=True)
    train.add_argument("--model-key", required=True)
    train.add_argument("--layer", type=int, required=True)
    train.add_argument("--regularization-grid", nargs="+", type=float, default=DEFAULT_REGULARIZATION_GRID)
    train.add_argument("--seed", type=int, default=DEFAULT_PROBE_CLASSIFIER_SEED)
    train.add_argument("--max-iterations", type=int, default=2_000)
    train.add_argument("--random-control-repeats", type=int, default=DEFAULT_RANDOM_CONTROL_REPEATS)

    compare = subparsers.add_parser("compare")
    compare.add_argument("--input", type=Path, default=DEFAULT_TRANSITION_PROBE_OUTPUT)
    compare.add_argument("--summary", type=Path, default=DEFAULT_TRANSITION_COMPARISON)
    compare.add_argument("--report", type=Path, default=DEFAULT_TRANSITION_RESULTS_REPORT)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)
    if args.command == "prepare":
        summary = prepare_transition_outcome_probe(
            args.results,
            args.output,
            args.summary,
            args.report,
            tokenizer_name=args.tokenizer,
        )
        print("Four-way transition-outcome probe manifests prepared")
        for split, values in summary["splits"].items():
            print(f"  {split}: {values['records']} examples; {values['labels']}")
        print(f"Readable report: {args.report}")
    elif args.command == "extract":
        state = extract_transition_outcome_activations(
            args.manifest,
            args.output,
            results_file=args.results,
            model_name=args.model,
            model_key=args.model_key,
            batch_size=args.batch_size,
            shard_size=args.shard_size,
            device=args.device,
            progress=lambda message: print(message, flush=True),
        )
        print(
            f"Transition activations complete: {state['completed_records']} examples, "
            f"{state['model']['representation_count']} representations"
        )
        print(f"State: {args.output / 'state.json'}")
    elif args.command == "validate":
        summary = validate_transition_outcome_activations(
            args.input, args.summary, args.report
        )
        print("Four-way transition activations validated")
        for split, values in summary["splits"].items():
            print(f"  {split}: {values['records']} examples")
        print(f"Readable report: {args.report}")
    elif args.command == "train-layer":
        summary = train_transition_outcome_probe_layer(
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
            f"{args.model_key} {summary['representation_name']} four-way probe complete"
        )
        print(f"Results: {args.output / 'results.json'}")
    elif args.command == "compare":
        summary = compare_transition_outcome_probes(
            args.input, args.summary, args.report
        )
        peak = summary["peak_sft_gain"]
        print("Base/SFT four-way transition probe comparison complete")
        print(
            f"  peak SFT gain: {peak['representation_name']} "
            f"({peak['difference']:+.2%})"
        )
        print(
            "  random-control means near chance: "
            f"{summary['quality_gate']['random_control_means_near_chance']}"
        )
        print(f"Readable report: {args.report}")


if __name__ == "__main__":
    main()

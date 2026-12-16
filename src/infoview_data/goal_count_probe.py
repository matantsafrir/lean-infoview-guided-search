"""Prepare and train zero/one/multiple-goal linear probes."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable

from infoview_data.annotations import GOAL_COUNT_CLASSIFIER, derive_goal_count
from infoview_data.extract import PROJECT_ROOT
from infoview_data.probe_activations import DEFAULT_FULL_ACTIVATION_ROOT
from infoview_data.probe_classifiers import (
    DEFAULT_PROBE_CLASSIFIER_SEED,
    DEFAULT_RANDOM_CONTROL_REPEATS,
    DEFAULT_REGULARIZATION_GRID,
    _id_hash,
    _layer_name,
    _load_activation_split,
    _write_npz,
)
from infoview_data.probe_plan import DEFAULT_PROBE_PLAN_DIRECTORY
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file
from infoview_data.token_audit import DEFAULT_FINAL_DATASET, DEFAULT_FINAL_INDEX


GOAL_COUNT_PROBE_SCHEMA_VERSION = "1.0.0"
GOAL_COUNT_NAMES = ("zero_goals", "one_goal", "multiple_goals")
DEFAULT_GOAL_COUNT_PROBE_ROOT = (
    PROJECT_ROOT / "data" / "intermediate" / "goal_count_probe"
)
DEFAULT_GOAL_COUNT_PROBE_SUMMARY = DEFAULT_GOAL_COUNT_PROBE_ROOT / "plan_summary.json"
DEFAULT_GOAL_COUNT_PROBE_REPORT = PROJECT_ROOT / "reports" / "goal_count_probe_plan.md"
DEFAULT_GOAL_COUNT_PROBE_OUTPUT = DEFAULT_GOAL_COUNT_PROBE_ROOT / "probes" / "full"
DEFAULT_GOAL_COUNT_PROBE_COMPARISON = DEFAULT_GOAL_COUNT_PROBE_OUTPUT / "comparison.json"
DEFAULT_GOAL_COUNT_PROBE_RESULTS_REPORT = (
    PROJECT_ROOT / "reports" / "goal_count_probe_full_results.md"
)
DEFAULT_GOAL_COUNT_PROBE_SEED = "goal-count-probe-v1"
DEFAULT_GOAL_COUNT_CONTROL_MEAN_TOLERANCE = 0.03


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _goal_class(count: int) -> int:
    return 0 if count == 0 else 1 if count == 1 else 2


def _stable_hash(seed: str, *values: object) -> str:
    text = "\0".join((seed, *(str(value) for value in values)))
    return hashlib.sha256(text.encode()).hexdigest()


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    _atomic_write_text(
        path,
        "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
            for row in rows
        ),
    )


def _counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    labels = Counter(row["label_name"] for row in rows)
    sources = Counter(row["source_kind"] for row in rows)
    return {
        "records": len(rows),
        "parents": len({row["parent_id"] for row in rows}),
        "labels": dict(labels),
        "sources": dict(sources),
    }


def _render_plan(summary: dict[str, Any]) -> str:
    lines = [
        "# Goal-count probe plan",
        "",
        "> At which layers can a linear classifier distinguish zero, one, or "
        "multiple active Lean goals, and how does this differ between the base "
        "and SFT models?",
        "",
        "Labels are counted directly from Lean's normalized Infoview target. "
        "No language model assigns the labels.",
        "",
        "| Dataset | Examples | Zero | One | Multiple |",
        "|---|---:|---:|---:|---:|",
    ]
    for key, title in (
        ("validation", "Validation"),
        ("test", "Natural test"),
        ("matched_test", "Length/source-matched test"),
    ):
        values = summary["datasets"][key]
        lines.append(
            f"| {title} | {values['records']:,} | "
            f"{values['labels'].get('zero_goals', 0):,} | "
            f"{values['labels'].get('one_goal', 0):,} | "
            f"{values['labels'].get('multiple_goals', 0):,} |"
        )
    lines.extend(
        [
            "",
            "The natural test is primary. The smaller matched test contains the "
            "same number of all three classes at each retained combination of "
            "exact prompt-token length and source type.",
            "",
            f"Matched-test retention: **{summary['matched_test_retention']:.1%}**.",
        ]
    )
    return "\n".join(lines) + "\n"


def prepare_goal_count_probe(
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    active_goal_plan_directory: Path = DEFAULT_PROBE_PLAN_DIRECTORY,
    output_directory: Path = DEFAULT_GOAL_COUNT_PROBE_ROOT,
    summary_file: Path = DEFAULT_GOAL_COUNT_PROBE_SUMMARY,
    report_file: Path = DEFAULT_GOAL_COUNT_PROBE_REPORT,
    *,
    seed: str = DEFAULT_GOAL_COUNT_PROBE_SEED,
) -> dict[str, Any]:
    """Derive goal-count labels while preserving the frozen proof splits/folds."""
    datasets = {}
    input_artifacts = {}
    for split in ("validation", "test"):
        dataset_file = dataset_directory / f"{split}.jsonl"
        index_file = index_directory / f"{split}.index.jsonl"
        plan_file = active_goal_plan_directory / f"{split}_manifest.jsonl"
        for path in (dataset_file, index_file, plan_file):
            if not path.is_file():
                raise ValueError(f"Missing goal-count input: {path}")
        data = list(_jsonl(dataset_file))
        indexes = list(_jsonl(index_file))
        plan = list(_jsonl(plan_file))
        if len(data) != len(indexes) or len(plan) != len(data):
            raise ValueError(f"Dataset/index/plan length mismatch for {split}")
        plan_by_id = {row["example_id"]: row for row in plan}
        rows = []
        for row_index, (record, index) in enumerate(zip(data, indexes, strict=True)):
            example_id = index["example_id"]
            plan_row = plan_by_id.get(example_id)
            if plan_row is None or plan_row["row_index"] != row_index:
                raise ValueError(f"Frozen plan mismatch for {example_id}")
            for field in ("parent_id", "source_kind", "split"):
                if plan_row.get(field) != index.get(field, split):
                    raise ValueError(f"Frozen-plan {field} mismatch for {example_id}")
            input_hash = hashlib.sha256(record["input"].encode()).hexdigest()
            if plan_row.get("input_sha256") != input_hash:
                raise ValueError(f"Frozen-plan input hash mismatch for {example_id}")
            count = derive_goal_count(record["target"])
            label = _goal_class(count)
            row = {
                **plan_row,
                "schema_version": GOAL_COUNT_PROBE_SCHEMA_VERSION,
                "classifier": GOAL_COUNT_CLASSIFIER,
                "goal_count": count,
                "label": label,
                "label_name": GOAL_COUNT_NAMES[label],
            }
            rows.append(row)
        datasets[split] = rows
        input_artifacts[split] = {
            "dataset_sha256": _sha256_file(dataset_file),
            "index_sha256": _sha256_file(index_file),
            "active_goal_plan_sha256": _sha256_file(plan_file),
        }

    cells: dict[tuple[str, int], dict[int, list[dict[str, Any]]]] = defaultdict(
        lambda: {0: [], 1: [], 2: []}
    )
    for row in datasets["test"]:
        cells[(row["source_kind"], row["prompt_tokens"])][row["label"]].append(row)
    matched = []
    for cell, classes in sorted(cells.items()):
        ordered = {
            label: sorted(
                values,
                key=lambda row: _stable_hash(
                    seed, "matched", cell, label, row["example_id"]
                ),
            )
            for label, values in classes.items()
        }
        retain = min(len(values) for values in ordered.values())
        for label in range(3):
            matched.extend(ordered[label][:retain])
    matched.sort(key=lambda row: row["row_index"])
    matched_cells = Counter(
        (row["source_kind"], row["prompt_tokens"], row["label"])
        for row in matched
    )
    for source, length in {(key[0], key[1]) for key in matched_cells}:
        values = [matched_cells[(source, length, label)] for label in range(3)]
        if len(set(values)) != 1:
            raise AssertionError("Goal-count matched test is not exactly balanced")
    datasets["matched_test"] = matched

    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    artifacts = {}
    for name, rows in datasets.items():
        path = output_directory / f"{name}_manifest.jsonl"
        _write_jsonl(path, rows)
        artifacts[name] = {"path": str(path), "sha256": _sha256_file(path)}
    summary = {
        "schema_version": GOAL_COUNT_PROBE_SCHEMA_VERSION,
        "state": "complete",
        "research_question": (
            "At which layers can a linear classifier distinguish zero, one, or "
            "multiple active Lean goals, and how does this differ between the "
            "base and SFT models?"
        ),
        "label_definition": {
            "classifier": GOAL_COUNT_CLASSIFIER,
            "0": "zero goals",
            "1": "exactly one goal",
            "2": "two or more goals",
        },
        "datasets": {name: _counts(rows) for name, rows in datasets.items()},
        "matched_test_retention": round(
            len(matched) / len(datasets["test"]), 6
        ),
        "quality_gate": {
            "frozen_splits_and_folds_reused": True,
            "all_three_classes_present": all(
                set(row["label"] for row in rows) == {0, 1, 2}
                for rows in datasets.values()
            ),
            "matched_test_exact_by_length_source": True,
        },
        "artifacts": {"inputs": input_artifacts, "outputs": artifacts},
    }
    if not summary["quality_gate"]["all_three_classes_present"]:
        raise ValueError("Every goal-count dataset must contain all three classes")
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_plan(summary))
    return summary


def _align_manifest(
    manifest_file: Path, metadata: list[dict[str, Any]]
) -> tuple[Any, Any, list[str]]:
    import numpy as np

    manifest = list(_jsonl(manifest_file))
    by_id = {row["example_id"]: row for row in manifest}
    if len(by_id) != len(manifest):
        raise ValueError(f"Duplicate IDs in {manifest_file}")
    if set(by_id) != {row["example_id"] for row in metadata}:
        raise ValueError(f"Manifest coverage differs from activations: {manifest_file}")
    labels = []
    folds = []
    parents = []
    for activation_row in metadata:
        row = by_id[activation_row["example_id"]]
        for field in ("parent_id", "source_kind", "input_sha256", "prompt_tokens"):
            if row.get(field) != activation_row.get(field):
                raise ValueError(f"{field} mismatch for {row['example_id']}")
        labels.append(row["label"])
        parents.append(row["parent_id"])
        if "fold" in row:
            folds.append(row["fold"])
    return (
        np.asarray(labels, dtype=np.int64),
        np.asarray(folds, dtype=np.int64) if folds else None,
        parents,
    )


def _matched_mask(
    matched_manifest: Path, test_metadata: list[dict[str, Any]]
) -> Any:
    import numpy as np

    ids = {row["example_id"] for row in _jsonl(matched_manifest)}
    if not ids:
        raise ValueError("Goal-count matched test is empty")
    test_ids = {row["example_id"] for row in test_metadata}
    if not ids <= test_ids:
        raise ValueError("Goal-count matched test contains unknown examples")
    return np.asarray([row["example_id"] in ids for row in test_metadata], dtype=bool)


def _multiclass_metrics(reference: Any, prediction: Any) -> dict[str, Any]:
    from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix

    matrix = confusion_matrix(reference, prediction, labels=[0, 1, 2])
    row_totals = matrix.sum(axis=1)
    recalls = [
        float(matrix[index, index] / row_totals[index]) if row_totals[index] else 0.0
        for index in range(3)
    ]
    return {
        "count": int(len(reference)),
        "accuracy": round(float(accuracy_score(reference, prediction)), 6),
        "balanced_accuracy": round(
            float(balanced_accuracy_score(reference, prediction)), 6
        ),
        "recall_by_class": {
            GOAL_COUNT_NAMES[index]: round(value, 6)
            for index, value in enumerate(recalls)
        },
        "confusion_matrix": matrix.astype(int).tolist(),
    }


def _decorrelated_multiclass_labels(reference: Any, rng: Any) -> Any:
    """Create random labels with nearly identical rates inside each real class."""
    import numpy as np

    reference = np.asarray(reference, dtype=np.int64)
    classes = np.asarray([0, 1, 2], dtype=np.int64)
    if set(np.unique(reference)) != set(classes):
        raise ValueError("Multiclass controls require all three classes")
    rates = np.bincount(reference, minlength=3) / len(reference)
    randomized = np.empty(len(reference), dtype=np.int64)
    for true_class in classes:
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
        "method": "random labels balanced within each real goal-count class",
        "repeats": len(scores),
        "chance_balanced_accuracy": round(1 / 3, 6),
        "balanced_accuracies": scores,
        "mean_balanced_accuracy": round(float(np.mean(scores)), 6),
        "standard_deviation": round(float(np.std(scores)), 6),
        "minimum_balanced_accuracy": round(min(scores), 6),
        "maximum_balanced_accuracy": round(max(scores), 6),
    }


def train_goal_count_probe_layer(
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
    """Train one class-balanced zero/one/multiple-goal linear probe."""
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
    except ImportError as error:
        raise RuntimeError("Install probe dependencies with `pip install -e '.[probe]'`") from error
    if layer < 0 or maximum_iterations <= 0 or random_control_repeats <= 0:
        raise ValueError("Layer, iterations, and controls must be valid positive values")
    if not regularization_grid or any(value <= 0 for value in regularization_grid):
        raise ValueError("Every inverse-regularization value must be positive")
    regularization_grid = tuple(sorted(set(regularization_grid)))
    validation_x, validation_metadata, validation_state = _load_activation_split(
        activation_directory / "validation", (layer,)
    )
    test_x, test_metadata, test_state = _load_activation_split(
        activation_directory / "test", (layer,)
    )
    if validation_state["signature"]["model_key"] != model_key:
        raise ValueError("Validation activations use a different model key")
    if test_state["signature"]["model_key"] != model_key:
        raise ValueError("Test activations use a different model key")
    validation_y, folds, validation_parents = _align_manifest(
        manifest_directory / "validation_manifest.jsonl", validation_metadata
    )
    test_y, test_folds, test_parents = _align_manifest(
        manifest_directory / "test_manifest.jsonl", test_metadata
    )
    if folds is None or test_folds is not None:
        raise ValueError("Goal-count validation folds are malformed")
    matched_mask = _matched_mask(
        manifest_directory / "matched_test_manifest.jsonl", test_metadata
    )
    if set(np.unique(validation_y)) != {0, 1, 2} or set(np.unique(test_y)) != {0, 1, 2}:
        raise ValueError("All three goal-count classes must be present")
    unique_folds = sorted(int(value) for value in np.unique(folds))
    x_validation = validation_x[:, 0, :].astype(np.float32)
    x_test = test_x[:, 0, :].astype(np.float32)
    fold_scores = {value: [] for value in regularization_grid}
    fold_iterations = {value: [] for value in regularization_grid}
    for held_out_fold in unique_folds:
        train_mask = folds != held_out_fold
        check_mask = folds == held_out_fold
        scaler = StandardScaler().fit(x_validation[train_mask])
        train_x = scaler.transform(x_validation[train_mask])
        check_x = scaler.transform(x_validation[check_mask])
        for inverse_regularization in regularization_grid:
            classifier = LogisticRegression(
                C=inverse_regularization,
                solver="lbfgs",
                class_weight="balanced",
                max_iter=maximum_iterations,
                random_state=seed,
            )
            classifier.fit(train_x, validation_y[train_mask])
            prediction = classifier.predict(check_x)
            fold_scores[inverse_regularization].append(
                _multiclass_metrics(validation_y[check_mask], prediction)[
                    "balanced_accuracy"
                ]
            )
            fold_iterations[inverse_regularization].append(
                int(classifier.n_iter_[0])
            )
    means = {value: sum(scores) / len(scores) for value, scores in fold_scores.items()}
    selected_c = max(regularization_grid, key=lambda value: (means[value], -value))
    scaler = StandardScaler().fit(x_validation)
    scaled_validation = scaler.transform(x_validation)
    scaled_test = scaler.transform(x_test)
    classifier = LogisticRegression(
        C=selected_c,
        solver="lbfgs",
        class_weight="balanced",
        max_iter=maximum_iterations,
        random_state=seed,
    )
    classifier.fit(scaled_validation, validation_y)
    test_prediction = classifier.predict(scaled_test)

    rng = np.random.default_rng(seed)
    controls = [
        _decorrelated_multiclass_labels(validation_y, rng)
        for _ in range(random_control_repeats)
    ]
    control_predictions = []
    control_iterations = []
    for labels in controls:
        control = LogisticRegression(
            C=selected_c,
            solver="lbfgs",
            class_weight="balanced",
            max_iter=maximum_iterations,
            random_state=seed,
        )
        control.fit(scaled_validation, labels)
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
        matched_test_mask=matched_mask,
    )
    summary = {
        "schema_version": GOAL_COUNT_PROBE_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "zero_one_multiple_goal_linear_probe",
        "model_key": model_key,
        "model": validation_state["model"],
        "representation_index": layer,
        "representation_name": _layer_name(layer),
        "regularization_selection": {
            "selected_inverse_strength_C": selected_c,
            "mean_balanced_accuracy_by_C": {
                str(value): round(score, 6) for value, score in means.items()
            },
            "balanced_accuracy_by_C_and_fold": {
                str(value): scores for value, scores in fold_scores.items()
            },
            "iterations_by_C_and_fold": {
                str(value): values for value, values in fold_iterations.items()
            },
        },
        "evaluation": {
            "natural_test": _multiclass_metrics(test_y, test_prediction),
            "matched_test": _multiclass_metrics(
                test_y[matched_mask], test_prediction[matched_mask]
            ),
            "random_controls_natural_test": _control_summary(
                test_y, control_predictions
            ),
            "random_controls_matched_test": _control_summary(
                test_y[matched_mask],
                [prediction[matched_mask] for prediction in control_predictions],
            ),
        },
        "counts": {
            "validation": len(validation_y),
            "natural_test": len(test_y),
            "matched_test": int(matched_mask.sum()),
            "validation_parents": len(set(validation_parents)),
            "test_parents": len(set(test_parents)),
        },
        "fit": {
            "final_iterations": int(classifier.n_iter_[0]),
            "random_control_iterations": control_iterations,
        },
        "artifacts": {
            "validation_ids_sha256": _id_hash(
                [row["example_id"] for row in validation_metadata]
            ),
            "test_ids_sha256": _id_hash(
                [row["example_id"] for row in test_metadata]
            ),
            "weights": str(weights_file),
            "weights_sha256": _sha256_file(weights_file),
        },
    }
    _atomic_write_json(output_directory / "results.json", summary)
    if progress is not None:
        progress(
            f"{model_key} {_layer_name(layer)}: natural "
            f"{summary['evaluation']['natural_test']['balanced_accuracy']:.2%}; "
            f"matched {summary['evaluation']['matched_test']['balanced_accuracy']:.2%}"
        )
    return summary


def _percent(value: float) -> str:
    return f"{value:.1%}"


def _render_results(summary: dict[str, Any]) -> str:
    lines = [
        "# Zero/one/multiple-goal linear probes",
        "",
        "Balanced accuracy averages recall across the three goal-count classes. "
        "Chance is 33.3%.",
        "",
        "| Representation | Base natural | SFT natural | Difference | Base matched | SFT matched | Difference |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary["layers"]:
        lines.append(
            f"| {row['representation_name']} | "
            f"{_percent(row['natural_test']['base_balanced_accuracy'])} | "
            f"{_percent(row['natural_test']['sft_balanced_accuracy'])} | "
            f"{row['natural_test']['difference']:+.1%} | "
            f"{_percent(row['matched_test']['base_balanced_accuracy'])} | "
            f"{_percent(row['matched_test']['sft_balanced_accuracy'])} | "
            f"{row['matched_test']['difference']:+.1%} |"
        )
    lines.extend(
        [
            "",
            "Classifiers use class-balanced training, proof-level validation "
            "folds, a natural proof-disjoint test, and an exact "
            "length/source-matched three-class control test.",
            "",
            f"Random-control means near one-third chance: "
            f"**{summary['quality_gate']['random_control_means_near_chance']}**.",
        ]
    )
    return "\n".join(lines) + "\n"


def compare_goal_count_probes(
    probe_root: Path = DEFAULT_GOAL_COUNT_PROBE_OUTPUT,
    summary_file: Path = DEFAULT_GOAL_COUNT_PROBE_COMPARISON,
    report_file: Path = DEFAULT_GOAL_COUNT_PROBE_RESULTS_REPORT,
) -> dict[str, Any]:
    """Validate and compare all base/SFT goal-count layer probes."""
    probe_root = probe_root.expanduser().resolve()
    first_path = probe_root / "base" / "layer-00" / "results.json"
    if not first_path.is_file():
        raise ValueError(f"Missing goal-count result: {first_path}")
    first = json.loads(first_path.read_text(encoding="utf-8"))
    count = int(first["model"]["representation_count"])
    results = {}
    for model_key in ("base", "sft"):
        results[model_key] = {}
        for layer in range(count):
            path = probe_root / model_key / f"layer-{layer:02d}" / "results.json"
            if not path.is_file():
                raise ValueError(f"Missing goal-count result: {path}")
            result = json.loads(path.read_text(encoding="utf-8"))
            if result.get("state") != "complete" or result.get("model_key") != model_key:
                raise ValueError(f"Invalid goal-count result: {path}")
            if result.get("representation_index") != layer:
                raise ValueError(f"Wrong representation in goal-count result: {path}")
            if int(result["model"]["representation_count"]) != count:
                raise ValueError("Goal-count representation counts differ")
            results[model_key][layer] = result
    reference = results["base"][0]
    layers = []
    control_means = []
    for layer in range(count):
        base = results["base"][layer]
        sft = results["sft"][layer]
        if base["counts"] != reference["counts"] or sft["counts"] != reference["counts"]:
            raise ValueError("Goal-count probe counts differ")
        for field in ("validation_ids_sha256", "test_ids_sha256"):
            if base["artifacts"][field] != reference["artifacts"][field] or sft["artifacts"][field] != reference["artifacts"][field]:
                raise ValueError("Goal-count probe examples differ")
        row = {
            "representation_index": layer,
            "representation_name": _layer_name(layer),
        }
        for subset in ("natural_test", "matched_test"):
            base_score = base["evaluation"][subset]["balanced_accuracy"]
            sft_score = sft["evaluation"][subset]["balanced_accuracy"]
            row[subset] = {
                "base_balanced_accuracy": base_score,
                "sft_balanced_accuracy": sft_score,
                "difference": round(sft_score - base_score, 6),
                "base_recall_by_class": base["evaluation"][subset]["recall_by_class"],
                "sft_recall_by_class": sft["evaluation"][subset]["recall_by_class"],
            }
        for result in (base, sft):
            control_means.append(
                result["evaluation"]["random_controls_matched_test"][
                    "mean_balanced_accuracy"
                ]
            )
        layers.append(row)
    maximum_deviation = max(abs(value - 1 / 3) for value in control_means)
    summary = {
        "schema_version": GOAL_COUNT_PROBE_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "base_vs_sft_zero_one_multiple_goal_probe",
        "counts": reference["counts"],
        "representation_count": count,
        "layers": layers,
        "quality_gate": {
            "all_representations_present": True,
            "same_examples": True,
            "chance_balanced_accuracy": round(1 / 3, 6),
            "maximum_random_control_mean_deviation": round(maximum_deviation, 6),
            "random_control_means_near_chance": (
                maximum_deviation <= DEFAULT_GOAL_COUNT_CONTROL_MEAN_TOLERANCE
            ),
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_results(summary))
    return summary

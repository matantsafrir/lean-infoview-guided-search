"""Train and compare regularized linear active-goal probes."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable, Iterable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.probe_activations import (
    DEFAULT_PILOT_ACTIVATION_ROOT,
    _activation_metadata,
)
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file


PROBE_CLASSIFIER_SCHEMA_VERSION = "1.0.0"
DEFAULT_PROBE_CLASSIFIER_SEED = 1729
DEFAULT_PROBE_LAYERS = (0, 1, 9, 18, 27, 36)
DEFAULT_REGULARIZATION_GRID = (0.0001, 0.001, 0.01, 0.1, 1.0, 10.0)
DEFAULT_PILOT_PROBE_ROOT = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "active_goal_probe"
    / "probes"
    / "pilot"
)
DEFAULT_PILOT_PROBE_COMPARISON = DEFAULT_PILOT_PROBE_ROOT / "comparison.json"
DEFAULT_PILOT_PROBE_REPORT = (
    PROJECT_ROOT / "reports" / "active_goal_probe_pilot_results.md"
)
DEFAULT_FULL_PROBE_ROOT = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "active_goal_probe"
    / "probes"
    / "full"
)
DEFAULT_FULL_PROBE_COMPARISON = DEFAULT_FULL_PROBE_ROOT / "comparison.json"
DEFAULT_FULL_PROBE_REPORT = (
    PROJECT_ROOT / "reports" / "active_goal_probe_full_results.md"
)
DEFAULT_MATCHED_TEST_MANIFEST = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "active_goal_probe"
    / "test_length_source_matched.jsonl"
)
DEFAULT_RANDOM_CONTROL_REPEATS = 20
DEFAULT_RANDOM_CONTROL_MEAN_TOLERANCE = 0.03


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _id_hash(values: list[str]) -> str:
    digest = hashlib.sha256()
    for value in values:
        digest.update(value.encode())
        digest.update(b"\0")
    return digest.hexdigest()


def _load_activation_split(
    directory: Path,
    selected_layers: tuple[int, ...],
) -> tuple[Any, list[dict[str, Any]], dict[str, Any]]:
    import numpy as np

    state_file = directory / "state.json"
    if not state_file.is_file():
        raise ValueError(f"Missing activation state: {state_file}")
    state = json.loads(state_file.read_text(encoding="utf-8"))
    if state.get("state") != "complete":
        raise ValueError(f"Activation extraction is not complete: {state_file}")
    representation_count = state["model"]["representation_count"]
    if not selected_layers:
        raise ValueError("At least one representation must be selected")
    if min(selected_layers) < 0 or max(selected_layers) >= representation_count:
        raise ValueError(
            f"Selected representation outside 0..{representation_count - 1}"
        )
    if len(set(selected_layers)) != len(selected_layers):
        raise ValueError("Selected representations must be unique")
    metadata = _activation_metadata(directory, state)
    arrays = []
    for shard in state["shards"]:
        array = np.load(
            directory / shard["activations_file"],
            allow_pickle=False,
        )
        arrays.append(array[:, selected_layers, :])
    activations = np.concatenate(arrays, axis=0)
    expected_shape = (
        len(metadata),
        len(selected_layers),
        state["model"]["hidden_size"],
    )
    if activations.shape != expected_shape:
        raise ValueError(
            f"Selected activations have shape {activations.shape}, expected "
            f"{expected_shape}"
        )
    return activations, metadata, state


def _binary_metrics(reference: Any, prediction: Any) -> dict[str, float | int]:
    from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix

    matrix = confusion_matrix(reference, prediction, labels=[0, 1])
    return {
        "count": int(len(reference)),
        "accuracy": round(float(accuracy_score(reference, prediction)), 6),
        "balanced_accuracy": round(
            float(balanced_accuracy_score(reference, prediction)), 6
        ),
        "true_negative": int(matrix[0, 0]),
        "false_positive": int(matrix[0, 1]),
        "false_negative": int(matrix[1, 0]),
        "true_positive": int(matrix[1, 1]),
    }


def _layer_name(layer: int) -> str:
    return "embedding" if layer == 0 else f"transformer_layer_{layer}"


def _write_npz(path: Path, **arrays: Any) -> None:
    import numpy as np

    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as stream:
        np.savez_compressed(stream, **arrays)
    os.replace(temporary, path)


def _decorrelated_random_labels(reference: Any, rng: Any) -> Any:
    """Randomize labels while preserving counts and minimizing correlation.

    A plain permutation can accidentally correlate with the real binary labels.
    This construction preserves the total positive count but distributes those
    positives across each real-label group as evenly as integer counts allow.
    Which examples receive the randomized positives remains random.
    """
    import numpy as np

    reference = np.asarray(reference, dtype=np.int64)
    if set(np.unique(reference)) != {0, 1}:
        raise ValueError("Random-label controls require both binary labels")
    total = len(reference)
    positive_total = int(reference.sum())
    positive_rate = positive_total / total
    groups = [np.flatnonzero(reference == label) for label in (0, 1)]
    positive_by_group = [int(round(len(group) * positive_rate)) for group in groups]
    difference = positive_total - sum(positive_by_group)
    if difference:
        positive_by_group[1] += difference
    randomized = np.zeros(total, dtype=np.int64)
    for group, positive_count in zip(groups, positive_by_group, strict=True):
        if not 0 <= positive_count <= len(group):
            raise AssertionError("Invalid randomized-label group count")
        selected = rng.choice(group, size=positive_count, replace=False)
        randomized[selected] = 1
    if int(randomized.sum()) != positive_total:
        raise AssertionError("Randomized labels did not preserve label counts")
    return randomized


def _random_control_summary(
    reference: Any,
    predictions: list[Any],
    train_correlations: list[float],
) -> dict[str, Any]:
    import numpy as np

    metrics = [_binary_metrics(reference, prediction) for prediction in predictions]
    scores = [float(row["balanced_accuracy"]) for row in metrics]
    return {
        "method": (
            "label-count-preserving random labels, balanced across each "
            "real-label group"
        ),
        "repeats": len(scores),
        "balanced_accuracies": scores,
        "mean_balanced_accuracy": round(float(np.mean(scores)), 6),
        "standard_deviation": round(float(np.std(scores)), 6),
        "minimum_balanced_accuracy": round(min(scores), 6),
        "maximum_balanced_accuracy": round(max(scores), 6),
        "maximum_absolute_train_label_correlation": round(
            max(abs(value) for value in train_correlations), 6
        ),
    }


def _matched_test_mask(
    manifest_file: Path,
    test_metadata: list[dict[str, Any]],
) -> tuple[Any, list[str]]:
    """Return the activation-row mask for the frozen matched-test manifest."""
    import numpy as np

    manifest = list(_jsonl(manifest_file))
    if not manifest:
        raise ValueError("Matched-test manifest is empty")
    manifest_by_id = {}
    for row in manifest:
        example_id = row.get("example_id")
        if not isinstance(example_id, str):
            raise ValueError("Every matched-test record needs an example ID")
        if example_id in manifest_by_id:
            raise ValueError(f"Duplicate matched-test example: {example_id}")
        if row.get("split") != "test":
            raise ValueError("Matched-test manifest may contain only test examples")
        manifest_by_id[example_id] = row
    test_by_id = {row["example_id"]: row for row in test_metadata}
    missing = set(manifest_by_id) - set(test_by_id)
    if missing:
        raise ValueError(
            f"Matched-test manifest contains {len(missing)} unknown examples"
        )
    for example_id, manifest_row in manifest_by_id.items():
        activation_row = test_by_id[example_id]
        for field in (
            "parent_id",
            "source_kind",
            "input_sha256",
            "prompt_tokens",
            "label",
        ):
            if activation_row.get(field) != manifest_row.get(field):
                raise ValueError(
                    f"Matched-test {field} differs for {example_id}"
                )
    mask = np.asarray(
        [row["example_id"] in manifest_by_id for row in test_metadata],
        dtype=bool,
    )
    labels = [
        row["label"]
        for row in test_metadata
        if row["example_id"] in manifest_by_id
    ]
    if labels.count(0) != labels.count(1):
        raise ValueError("Matched-test labels are not balanced")
    matched_ids = [
        row["example_id"]
        for row, keep in zip(test_metadata, mask, strict=True)
        if keep
    ]
    return mask, matched_ids


def train_active_goal_probe_pilot(
    activation_directory: Path,
    output_directory: Path,
    *,
    model_key: str,
    selected_layers: tuple[int, ...] = DEFAULT_PROBE_LAYERS,
    regularization_grid: tuple[float, ...] = DEFAULT_REGULARIZATION_GRID,
    seed: int = DEFAULT_PROBE_CLASSIFIER_SEED,
    maximum_iterations: int = 5_000,
    random_control_repeats: int = DEFAULT_RANDOM_CONTROL_REPEATS,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Select L2 strength by proof folds, refit, and evaluate pilot probes."""
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
    except ImportError as error:
        raise RuntimeError(
            "Install classifier dependencies with `pip install -e '.[probe]'`"
        ) from error
    if not regularization_grid or any(value <= 0 for value in regularization_grid):
        raise ValueError("Every inverse-regularization value must be positive")
    if maximum_iterations <= 0:
        raise ValueError("Maximum iterations must be positive")
    if random_control_repeats <= 0:
        raise ValueError("Random-control repeats must be positive")
    selected_layers = tuple(selected_layers)
    regularization_grid = tuple(sorted(set(regularization_grid)))
    validation_x, validation_metadata, validation_state = _load_activation_split(
        activation_directory / "validation", selected_layers
    )
    test_x, test_metadata, test_state = _load_activation_split(
        activation_directory / "test", selected_layers
    )
    if validation_state["signature"]["model_key"] != model_key:
        raise ValueError("Validation activations use a different model key")
    if test_state["signature"]["model_key"] != model_key:
        raise ValueError("Test activations use a different model key")
    if validation_state["model"] != test_state["model"]:
        raise ValueError("Validation and test activations use different models")
    if any("fold" not in row for row in validation_metadata):
        raise ValueError("Every pilot validation example needs a proof-level fold")
    if any("fold" in row for row in test_metadata):
        raise ValueError("Pilot test metadata must not contain validation folds")
    validation_y = np.asarray(
        [row["label"] for row in validation_metadata], dtype=np.int64
    )
    test_y = np.asarray([row["label"] for row in test_metadata], dtype=np.int64)
    folds = np.asarray([row["fold"] for row in validation_metadata], dtype=np.int64)
    unique_folds = sorted(int(value) for value in np.unique(folds))
    if len(unique_folds) < 2:
        raise ValueError("Pilot validation requires at least two proof folds")
    if set(np.unique(validation_y)) != {0, 1} or set(np.unique(test_y)) != {0, 1}:
        raise ValueError("Both labels must be present in validation and test")

    control_rng = np.random.default_rng(seed)
    random_control_labels = [
        _decorrelated_random_labels(validation_y, control_rng)
        for _ in range(random_control_repeats)
    ]
    control_correlations = [
        float(np.corrcoef(validation_y, labels)[0, 1])
        for labels in random_control_labels
    ]
    coefficients = []
    intercepts = []
    means = []
    scales = []
    selected_cs = []
    layer_results = []

    for position, layer in enumerate(selected_layers):
        x_validation = validation_x[:, position, :].astype(np.float32)
        x_test = test_x[:, position, :].astype(np.float32)
        fold_scores: dict[float, list[float]] = {
            value: [] for value in regularization_grid
        }
        fold_iterations: dict[float, list[int]] = {
            value: [] for value in regularization_grid
        }
        for held_out_fold in unique_folds:
            train_mask = folds != held_out_fold
            check_mask = folds == held_out_fold
            scaler = StandardScaler().fit(x_validation[train_mask])
            train_x = scaler.transform(x_validation[train_mask])
            check_x = scaler.transform(x_validation[check_mask])
            for inverse_regularization in regularization_grid:
                classifier = LogisticRegression(
                    penalty="l2",
                    C=inverse_regularization,
                    solver="liblinear",
                    max_iter=maximum_iterations,
                    random_state=seed,
                )
                classifier.fit(train_x, validation_y[train_mask])
                prediction = classifier.predict(check_x)
                metrics = _binary_metrics(validation_y[check_mask], prediction)
                fold_scores[inverse_regularization].append(
                    metrics["balanced_accuracy"]
                )
                fold_iterations[inverse_regularization].append(
                    int(classifier.n_iter_[0])
                )
        mean_scores = {
            value: sum(scores) / len(scores)
            for value, scores in fold_scores.items()
        }
        selected_c = max(
            regularization_grid,
            key=lambda value: (mean_scores[value], -value),
        )
        scaler = StandardScaler().fit(x_validation)
        scaled_validation = scaler.transform(x_validation)
        scaled_test = scaler.transform(x_test)
        classifier = LogisticRegression(
            penalty="l2",
            C=selected_c,
            solver="liblinear",
            max_iter=maximum_iterations,
            random_state=seed,
        )
        classifier.fit(scaled_validation, validation_y)
        test_prediction = classifier.predict(scaled_test)
        control_predictions = []
        control_iterations = []
        for control_labels in random_control_labels:
            control_classifier = LogisticRegression(
                penalty="l2",
                C=selected_c,
                solver="liblinear",
                max_iter=maximum_iterations,
                random_state=seed,
            )
            control_classifier.fit(scaled_validation, control_labels)
            control_predictions.append(control_classifier.predict(scaled_test))
            control_iterations.append(int(control_classifier.n_iter_[0]))

        coefficients.append(classifier.coef_[0].astype(np.float32))
        intercepts.append(float(classifier.intercept_[0]))
        means.append(scaler.mean_.astype(np.float32))
        scales.append(scaler.scale_.astype(np.float32))
        selected_cs.append(selected_c)
        layer_results.append(
            {
                "representation_index": layer,
                "representation_name": _layer_name(layer),
                "regularization_selection": {
                    "selected_inverse_strength_C": selected_c,
                    "mean_balanced_accuracy_by_C": {
                        str(value): round(mean_scores[value], 6)
                        for value in regularization_grid
                    },
                    "balanced_accuracy_by_C_and_fold": {
                        str(value): scores
                        for value, scores in fold_scores.items()
                    },
                    "iterations_by_C_and_fold": {
                        str(value): values
                        for value, values in fold_iterations.items()
                    },
                },
                "test": _binary_metrics(test_y, test_prediction),
                "random_label_controls": _random_control_summary(
                    test_y,
                    control_predictions,
                    control_correlations,
                ),
                "final_iterations": int(classifier.n_iter_[0]),
                "random_control_iterations": control_iterations,
            }
        )
        if progress is not None:
            progress(
                f"{model_key}: trained {_layer_name(layer)}; "
                f"pilot test balanced accuracy "
                f"{layer_results[-1]['test']['balanced_accuracy']:.2%}"
            )

    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    weights_file = output_directory / "probes.npz"
    _write_npz(
        weights_file,
        representation_indices=np.asarray(selected_layers, dtype=np.int64),
        coefficients=np.stack(coefficients),
        intercepts=np.asarray(intercepts, dtype=np.float32),
        scaler_means=np.stack(means),
        scaler_scales=np.stack(scales),
        selected_inverse_regularization=np.asarray(selected_cs, dtype=np.float64),
    )
    validation_ids = [row["example_id"] for row in validation_metadata]
    test_ids = [row["example_id"] for row in test_metadata]
    summary = {
        "schema_version": PROBE_CLASSIFIER_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "active_goal_linear_probe_pilot",
        "model_key": model_key,
        "model": validation_state["model"],
        "probe": {
            "classifier": "L2-regularized binary logistic regression",
            "feature_standardization": "fit on probe-training data only",
            "selection_metric": "mean proof-fold balanced accuracy",
            "regularization_parameter": (
                "C is inverse strength; smaller C means stronger regularization"
            ),
            "regularization_grid": list(regularization_grid),
            "validation_folds": unique_folds,
            "seed": seed,
            "selected_representations": list(selected_layers),
            "position": "final_nonpadding_prompt_token",
        },
        "counts": {
            "validation": len(validation_metadata),
            "test": len(test_metadata),
            "validation_parents": len(
                {row["parent_id"] for row in validation_metadata}
            ),
            "test_parents": len({row["parent_id"] for row in test_metadata}),
        },
        "controls": {
            "test_is_exact_length_and_source_matched": True,
            "chance_balanced_accuracy": 0.5,
            "random_validation_labels": True,
            "random_control_repeats": random_control_repeats,
            "random_labels_preserve_label_counts": True,
            "random_labels_decorrelated_from_real_labels": True,
        },
        "layers": layer_results,
        "artifacts": {
            "validation_activation_state_sha256": _sha256_file(
                activation_directory / "validation" / "state.json"
            ),
            "test_activation_state_sha256": _sha256_file(
                activation_directory / "test" / "state.json"
            ),
            "validation_example_ids_sha256": _id_hash(validation_ids),
            "test_example_ids_sha256": _id_hash(test_ids),
            "weights": str(weights_file),
            "weights_sha256": _sha256_file(weights_file),
        },
    }
    summary_file = output_directory / "results.json"
    _atomic_write_json(summary_file, summary)
    return summary


def train_active_goal_probe_full_layer(
    activation_directory: Path,
    output_directory: Path,
    matched_test_manifest: Path = DEFAULT_MATCHED_TEST_MANIFEST,
    *,
    model_key: str,
    layer: int,
    regularization_grid: tuple[float, ...] = DEFAULT_REGULARIZATION_GRID,
    seed: int = DEFAULT_PROBE_CLASSIFIER_SEED,
    maximum_iterations: int = 5_000,
    random_control_repeats: int = DEFAULT_RANDOM_CONTROL_REPEATS,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Train and evaluate one full-data probe representation.

    A separate invocation per layer lets the 37 layers and two models run as
    independent CPU jobs. Regularization is selected using proof-level folds
    from the full validation set. The frozen natural and matched test sets are
    used only after that selection.
    """
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
    except ImportError as error:
        raise RuntimeError(
            "Install classifier dependencies with `pip install -e '.[probe]'`"
        ) from error
    if layer < 0:
        raise ValueError("Representation index must be nonnegative")
    if not regularization_grid or any(value <= 0 for value in regularization_grid):
        raise ValueError("Every inverse-regularization value must be positive")
    if maximum_iterations <= 0:
        raise ValueError("Maximum iterations must be positive")
    if random_control_repeats <= 0:
        raise ValueError("Random-control repeats must be positive")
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
    if validation_state["model"] != test_state["model"]:
        raise ValueError("Validation and test activations use different models")
    if any("fold" not in row for row in validation_metadata):
        raise ValueError("Every validation example needs a proof-level fold")
    if any("fold" in row for row in test_metadata):
        raise ValueError("Test metadata must not contain validation folds")

    validation_y = np.asarray(
        [row["label"] for row in validation_metadata], dtype=np.int64
    )
    test_y = np.asarray([row["label"] for row in test_metadata], dtype=np.int64)
    folds = np.asarray([row["fold"] for row in validation_metadata], dtype=np.int64)
    unique_folds = sorted(int(value) for value in np.unique(folds))
    if len(unique_folds) < 2:
        raise ValueError("Validation requires at least two proof folds")
    if set(np.unique(validation_y)) != {0, 1} or set(np.unique(test_y)) != {0, 1}:
        raise ValueError("Both labels must be present in validation and test")
    matched_mask, matched_ids = _matched_test_mask(
        matched_test_manifest, test_metadata
    )

    x_validation = validation_x[:, 0, :].astype(np.float32)
    x_test = test_x[:, 0, :].astype(np.float32)
    fold_scores: dict[float, list[float]] = {
        value: [] for value in regularization_grid
    }
    fold_iterations: dict[float, list[int]] = {
        value: [] for value in regularization_grid
    }
    for held_out_fold in unique_folds:
        train_mask = folds != held_out_fold
        check_mask = folds == held_out_fold
        scaler = StandardScaler().fit(x_validation[train_mask])
        train_x = scaler.transform(x_validation[train_mask])
        check_x = scaler.transform(x_validation[check_mask])
        for inverse_regularization in regularization_grid:
            classifier = LogisticRegression(
                penalty="l2",
                C=inverse_regularization,
                solver="liblinear",
                max_iter=maximum_iterations,
                random_state=seed,
            )
            classifier.fit(train_x, validation_y[train_mask])
            prediction = classifier.predict(check_x)
            fold_scores[inverse_regularization].append(
                _binary_metrics(validation_y[check_mask], prediction)[
                    "balanced_accuracy"
                ]
            )
            fold_iterations[inverse_regularization].append(
                int(classifier.n_iter_[0])
            )
    mean_scores = {
        value: sum(scores) / len(scores) for value, scores in fold_scores.items()
    }
    selected_c = max(
        regularization_grid,
        key=lambda value: (mean_scores[value], -value),
    )

    scaler = StandardScaler().fit(x_validation)
    scaled_validation = scaler.transform(x_validation)
    scaled_test = scaler.transform(x_test)
    classifier = LogisticRegression(
        penalty="l2",
        C=selected_c,
        solver="liblinear",
        max_iter=maximum_iterations,
        random_state=seed,
    )
    classifier.fit(scaled_validation, validation_y)
    test_prediction = classifier.predict(scaled_test)

    control_rng = np.random.default_rng(seed)
    random_control_labels = [
        _decorrelated_random_labels(validation_y, control_rng)
        for _ in range(random_control_repeats)
    ]
    control_correlations = [
        float(np.corrcoef(validation_y, labels)[0, 1])
        for labels in random_control_labels
    ]
    control_predictions = []
    control_iterations = []
    for control_labels in random_control_labels:
        control_classifier = LogisticRegression(
            penalty="l2",
            C=selected_c,
            solver="liblinear",
            max_iter=maximum_iterations,
            random_state=seed,
        )
        control_classifier.fit(scaled_validation, control_labels)
        control_predictions.append(control_classifier.predict(scaled_test))
        control_iterations.append(int(control_classifier.n_iter_[0]))

    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    weights_file = output_directory / "probe.npz"
    _write_npz(
        weights_file,
        representation_index=np.asarray(layer, dtype=np.int64),
        coefficients=classifier.coef_[0].astype(np.float32),
        intercept=np.asarray(classifier.intercept_[0], dtype=np.float32),
        scaler_mean=scaler.mean_.astype(np.float32),
        scaler_scale=scaler.scale_.astype(np.float32),
        selected_inverse_regularization=np.asarray(selected_c, dtype=np.float64),
        test_labels=test_y.astype(np.int8),
        test_predictions=test_prediction.astype(np.int8),
        random_control_test_predictions=np.stack(control_predictions).astype(np.int8),
        matched_test_mask=matched_mask,
    )
    validation_ids = [row["example_id"] for row in validation_metadata]
    test_ids = [row["example_id"] for row in test_metadata]
    summary = {
        "schema_version": PROBE_CLASSIFIER_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "active_goal_linear_probe_full_layer",
        "model_key": model_key,
        "model": validation_state["model"],
        "representation_index": layer,
        "representation_name": _layer_name(layer),
        "probe": {
            "classifier": "L2-regularized binary logistic regression",
            "feature_standardization": "fit on probe-training data only",
            "selection_metric": "mean proof-fold balanced accuracy",
            "regularization_grid": list(regularization_grid),
            "validation_folds": unique_folds,
            "seed": seed,
            "position": "final_nonpadding_prompt_token",
        },
        "regularization_selection": {
            "selected_inverse_strength_C": selected_c,
            "mean_balanced_accuracy_by_C": {
                str(value): round(mean_scores[value], 6)
                for value in regularization_grid
            },
            "balanced_accuracy_by_C_and_fold": {
                str(value): scores for value, scores in fold_scores.items()
            },
            "iterations_by_C_and_fold": {
                str(value): values for value, values in fold_iterations.items()
            },
        },
        "evaluation": {
            "natural_test": _binary_metrics(test_y, test_prediction),
            "matched_test": _binary_metrics(
                test_y[matched_mask], test_prediction[matched_mask]
            ),
            "random_label_controls_natural_test": _random_control_summary(
                test_y,
                control_predictions,
                control_correlations,
            ),
            "random_label_controls_matched_test": _random_control_summary(
                test_y[matched_mask],
                [prediction[matched_mask] for prediction in control_predictions],
                control_correlations,
            ),
        },
        "counts": {
            "validation": len(validation_metadata),
            "natural_test": len(test_metadata),
            "matched_test": int(matched_mask.sum()),
            "validation_parents": len(
                {row["parent_id"] for row in validation_metadata}
            ),
            "test_parents": len({row["parent_id"] for row in test_metadata}),
        },
        "fit": {
            "final_iterations": int(classifier.n_iter_[0]),
            "random_control_iterations": control_iterations,
        },
        "artifacts": {
            "validation_activation_state_sha256": _sha256_file(
                activation_directory / "validation" / "state.json"
            ),
            "test_activation_state_sha256": _sha256_file(
                activation_directory / "test" / "state.json"
            ),
            "matched_test_manifest_sha256": _sha256_file(matched_test_manifest),
            "validation_example_ids_sha256": _id_hash(validation_ids),
            "test_example_ids_sha256": _id_hash(test_ids),
            "matched_test_example_ids_sha256": _id_hash(matched_ids),
            "weights": str(weights_file),
            "weights_sha256": _sha256_file(weights_file),
        },
    }
    results_file = output_directory / "results.json"
    _atomic_write_json(results_file, summary)
    if progress is not None:
        progress(
            f"{model_key} {_layer_name(layer)}: natural test "
            f"{summary['evaluation']['natural_test']['balanced_accuracy']:.2%}; "
            f"matched test "
            f"{summary['evaluation']['matched_test']['balanced_accuracy']:.2%}"
        )
    return summary


def _percent(value: float) -> str:
    return f"{value:.1%}"


def _render_comparison(summary: dict[str, Any]) -> str:
    lines = [
        "# Active-goal linear probe pilot",
        "",
        "> At which layers can a linear classifier predict whether active Lean "
        "goals remain, and how does this differ between the base and SFT models?",
        "",
        "This is a pilot on 2,000 validation and 2,000 test examples. The test "
        "examples are exactly matched by prompt length and source type across the "
        "two labels.",
        "",
        "Balanced accuracy is the average accuracy on active-goal and no-goal "
        "examples. Chance is 50%.",
        "",
        "| Representation | Base | SFT | SFT − base | Base random controls | SFT random controls |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in summary["layers"]:
        lines.append(
            f"| {row['representation_name']} | "
            f"{_percent(row['base_balanced_accuracy'])} | "
            f"{_percent(row['sft_balanced_accuracy'])} | "
            f"{row['difference']:+.1%} | "
            f"{_percent(row['base_random_control_mean'])} "
            f"[{_percent(row['base_random_control_minimum'])}, "
            f"{_percent(row['base_random_control_maximum'])}] | "
            f"{_percent(row['sft_random_control_mean'])} "
            f"[{_percent(row['sft_random_control_minimum'])}, "
            f"{_percent(row['sft_random_control_maximum'])}] |"
        )
    lines.extend(
        [
            "",
            "## Experimental safeguards",
            "",
            "- The language models were frozen.",
            "- Regularization was selected only with proof-level validation folds.",
            "- The test set did not influence regularization selection.",
            "- Base and SFT probes used identical examples and procedures.",
            "- Twenty decorrelated random-label fits provide a chance-level "
            "control distribution for every representation.",
            f"- Every random-control mean is within three percentage points "
            f"of chance: "
            f"**{summary['quality_gate']['random_control_means_near_chance']}**",
            "",
            "This pilot establishes whether the approach works. It does not yet "
            "replace the planned full 37-representation experiment on all "
            "validation and test examples.",
        ]
    )
    return "\n".join(lines) + "\n"


def compare_active_goal_probe_pilot(
    probe_root: Path = DEFAULT_PILOT_PROBE_ROOT,
    summary_file: Path = DEFAULT_PILOT_PROBE_COMPARISON,
    report_file: Path = DEFAULT_PILOT_PROBE_REPORT,
) -> dict[str, Any]:
    """Validate and compare completed base and SFT pilot probe results."""
    results = {}
    for model_key in ("base", "sft"):
        path = probe_root / model_key / "results.json"
        if not path.is_file():
            raise ValueError(f"Missing pilot probe results: {path}")
        result = json.loads(path.read_text(encoding="utf-8"))
        if result.get("state") != "complete" or result.get("model_key") != model_key:
            raise ValueError(f"Invalid {model_key} pilot probe results")
        results[model_key] = result
    base = results["base"]
    sft = results["sft"]
    if base["artifacts"]["validation_example_ids_sha256"] != sft["artifacts"][
        "validation_example_ids_sha256"
    ]:
        raise ValueError("Base/SFT validation examples differ")
    if base["artifacts"]["test_example_ids_sha256"] != sft["artifacts"][
        "test_example_ids_sha256"
    ]:
        raise ValueError("Base/SFT test examples differ")
    base_layers = {row["representation_index"]: row for row in base["layers"]}
    sft_layers = {row["representation_index"]: row for row in sft["layers"]}
    if set(base_layers) != set(sft_layers):
        raise ValueError("Base/SFT selected representations differ")
    layers = []
    for index in sorted(base_layers):
        base_row = base_layers[index]
        sft_row = sft_layers[index]
        base_score = base_row["test"]["balanced_accuracy"]
        sft_score = sft_row["test"]["balanced_accuracy"]
        layers.append(
            {
                "representation_index": index,
                "representation_name": base_row["representation_name"],
                "base_balanced_accuracy": base_score,
                "sft_balanced_accuracy": sft_score,
                "difference": round(sft_score - base_score, 6),
                "base_random_control_mean": base_row["random_label_controls"][
                    "mean_balanced_accuracy"
                ],
                "base_random_control_minimum": base_row[
                    "random_label_controls"
                ]["minimum_balanced_accuracy"],
                "base_random_control_maximum": base_row[
                    "random_label_controls"
                ]["maximum_balanced_accuracy"],
                "sft_random_control_mean": sft_row["random_label_controls"][
                    "mean_balanced_accuracy"
                ],
                "sft_random_control_minimum": sft_row[
                    "random_label_controls"
                ]["minimum_balanced_accuracy"],
                "sft_random_control_maximum": sft_row[
                    "random_label_controls"
                ]["maximum_balanced_accuracy"],
                "base_selected_C": base_row["regularization_selection"][
                    "selected_inverse_strength_C"
                ],
                "sft_selected_C": sft_row["regularization_selection"][
                    "selected_inverse_strength_C"
                ],
            }
        )
    control_means = [
        row[key]
        for row in layers
        for key in (
            "base_random_control_mean",
            "sft_random_control_mean",
        )
    ]
    maximum_control_mean_deviation = max(
        abs(score - 0.5) for score in control_means
    )
    summary = {
        "schema_version": PROBE_CLASSIFIER_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "base_vs_sft_active_goal_linear_probe_pilot",
        "counts": base["counts"],
        "layers": layers,
        "quality_gate": {
            "same_validation_examples": True,
            "same_test_examples": True,
            "same_selected_representations": True,
            "test_is_exact_length_and_source_matched": True,
            "random_control_mean_tolerance": DEFAULT_RANDOM_CONTROL_MEAN_TOLERANCE,
            "maximum_random_control_mean_deviation_from_chance": round(
                maximum_control_mean_deviation, 6
            ),
            "random_control_means_near_chance": (
                maximum_control_mean_deviation
                <= DEFAULT_RANDOM_CONTROL_MEAN_TOLERANCE
            ),
        },
        "artifacts": {
            "base_results_sha256": _sha256_file(
                probe_root / "base" / "results.json"
            ),
            "sft_results_sha256": _sha256_file(
                probe_root / "sft" / "results.json"
            ),
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_comparison(summary))
    return summary


def _render_full_comparison(summary: dict[str, Any]) -> str:
    lines = [
        "# Active-goal linear probe: full experiment",
        "",
        "> At which layers can a linear classifier predict whether active Lean "
        "goals remain, and how does this differ between the base and SFT models?",
        "",
        "Each classifier was trained on every validation example after choosing "
        "its regularization strength with proof-level validation folds. The "
        "natural test is the primary result. The matched test controls exactly "
        "for prompt-token length and data source.",
        "",
        "Balanced accuracy averages accuracy on active-goal and no-goal "
        "examples. Chance is 50%.",
        "",
        "| Representation | Base natural | SFT natural | Difference | "
        "Base matched | SFT matched | Difference |",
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
            "## Safeguards",
            "",
            "- The language models remained frozen.",
            "- Base and SFT classifiers used identical examples and procedures.",
            "- All snapshots from one proof stayed in the same validation fold.",
            "- Neither test set influenced classifier selection.",
            "- Twenty decorrelated random-label classifiers were trained for "
            "every representation.",
            f"- Every matched-test random-control mean is within three percentage "
            f"points of chance: "
            f"**{summary['quality_gate']['random_control_means_near_chance']}**",
            "",
            "A successful linear probe shows that the information is linearly "
            "readable from a representation. It does not by itself show that the "
            "model causally uses that information.",
        ]
    )
    return "\n".join(lines) + "\n"


def compare_active_goal_probe_full(
    probe_root: Path = DEFAULT_FULL_PROBE_ROOT,
    summary_file: Path = DEFAULT_FULL_PROBE_COMPARISON,
    report_file: Path = DEFAULT_FULL_PROBE_REPORT,
) -> dict[str, Any]:
    """Merge, validate, and compare all full-data layer probe results."""
    probe_root = probe_root.expanduser().resolve()
    first_file = probe_root / "base" / "layer-00" / "results.json"
    if not first_file.is_file():
        raise ValueError(f"Missing full probe result: {first_file}")
    first = json.loads(first_file.read_text(encoding="utf-8"))
    representation_count = int(first["model"]["representation_count"])
    expected_layers = list(range(representation_count))
    results: dict[str, dict[int, dict[str, Any]]] = {}
    for model_key in ("base", "sft"):
        model_results = {}
        for layer in expected_layers:
            path = (
                probe_root
                / model_key
                / f"layer-{layer:02d}"
                / "results.json"
            )
            if not path.is_file():
                raise ValueError(f"Missing full probe result: {path}")
            result = json.loads(path.read_text(encoding="utf-8"))
            if result.get("state") != "complete":
                raise ValueError(f"Incomplete full probe result: {path}")
            if result.get("model_key") != model_key:
                raise ValueError(f"Wrong model key in full probe result: {path}")
            if result.get("representation_index") != layer:
                raise ValueError(f"Wrong representation in full probe result: {path}")
            if int(result["model"]["representation_count"]) != representation_count:
                raise ValueError("Full probe representation counts differ")
            model_results[layer] = result
        results[model_key] = model_results

    reference = results["base"][0]
    identity_fields = (
        "validation_example_ids_sha256",
        "test_example_ids_sha256",
        "matched_test_example_ids_sha256",
        "matched_test_manifest_sha256",
    )
    for model_results in results.values():
        for result in model_results.values():
            for field in identity_fields:
                if result["artifacts"][field] != reference["artifacts"][field]:
                    raise ValueError(f"Full probe examples differ on {field}")
            if result["counts"] != reference["counts"]:
                raise ValueError("Full probe dataset counts differ")

    layers = []
    control_means = []
    for layer in expected_layers:
        base = results["base"][layer]
        sft = results["sft"][layer]
        row: dict[str, Any] = {
            "representation_index": layer,
            "representation_name": _layer_name(layer),
            "natural_test": {},
            "matched_test": {},
            "base_selected_C": base["regularization_selection"][
                "selected_inverse_strength_C"
            ],
            "sft_selected_C": sft["regularization_selection"][
                "selected_inverse_strength_C"
            ],
        }
        for evaluation_name in ("natural_test", "matched_test"):
            base_score = base["evaluation"][evaluation_name]["balanced_accuracy"]
            sft_score = sft["evaluation"][evaluation_name]["balanced_accuracy"]
            row[evaluation_name] = {
                "base_balanced_accuracy": base_score,
                "sft_balanced_accuracy": sft_score,
                "difference": round(sft_score - base_score, 6),
            }
        for model_result in (base, sft):
            control_means.append(
                model_result["evaluation"][
                    "random_label_controls_matched_test"
                ]["mean_balanced_accuracy"]
            )
        row["controls"] = {
            "base_random_matched_mean": base["evaluation"][
                "random_label_controls_matched_test"
            ]["mean_balanced_accuracy"],
            "base_random_matched_minimum": base["evaluation"][
                "random_label_controls_matched_test"
            ]["minimum_balanced_accuracy"],
            "base_random_matched_maximum": base["evaluation"][
                "random_label_controls_matched_test"
            ]["maximum_balanced_accuracy"],
            "sft_random_matched_mean": sft["evaluation"][
                "random_label_controls_matched_test"
            ]["mean_balanced_accuracy"],
            "sft_random_matched_minimum": sft["evaluation"][
                "random_label_controls_matched_test"
            ]["minimum_balanced_accuracy"],
            "sft_random_matched_maximum": sft["evaluation"][
                "random_label_controls_matched_test"
            ]["maximum_balanced_accuracy"],
        }
        layers.append(row)

    maximum_control_mean_deviation = max(
        abs(score - 0.5) for score in control_means
    )
    summary = {
        "schema_version": PROBE_CLASSIFIER_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "base_vs_sft_active_goal_linear_probe_full",
        "counts": reference["counts"],
        "representation_count": representation_count,
        "layers": layers,
        "quality_gate": {
            "same_validation_examples": True,
            "same_natural_test_examples": True,
            "same_matched_test_examples": True,
            "all_representations_present": True,
            "random_control_mean_tolerance": DEFAULT_RANDOM_CONTROL_MEAN_TOLERANCE,
            "maximum_random_control_mean_deviation_from_chance": round(
                maximum_control_mean_deviation, 6
            ),
            "random_control_means_near_chance": (
                maximum_control_mean_deviation
                <= DEFAULT_RANDOM_CONTROL_MEAN_TOLERANCE
            ),
        },
        "artifacts": {
            "probe_root": str(probe_root),
            **{field: reference["artifacts"][field] for field in identity_fields},
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(
        report_file.expanduser().resolve(), _render_full_comparison(summary)
    )
    return summary

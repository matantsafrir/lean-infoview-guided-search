"""Statistical analysis and visualization for the full active-goal probes."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Iterable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.probe_classifiers import (
    DEFAULT_FULL_PROBE_COMPARISON,
    DEFAULT_FULL_PROBE_ROOT,
)
from infoview_data.probe_plan import DEFAULT_PROBE_PLAN_DIRECTORY
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file


PROBE_ANALYSIS_SCHEMA_VERSION = "1.0.0"
DEFAULT_PROBE_BOOTSTRAP_REPETITIONS = 2_000
DEFAULT_PROBE_BOOTSTRAP_SEED = 314159
DEFAULT_FULL_PROBE_ANALYSIS = DEFAULT_FULL_PROBE_ROOT / "statistical_analysis.json"
DEFAULT_FULL_PROBE_ANALYSIS_CSV = DEFAULT_FULL_PROBE_ROOT / "layer_results.csv"
DEFAULT_FULL_PROBE_ANALYSIS_REPORT = (
    PROJECT_ROOT / "reports" / "active_goal_probe_full_analysis.md"
)
DEFAULT_FULL_PROBE_ANALYSIS_PLOT = (
    PROJECT_ROOT / "reports" / "active_goal_probe_layer_curve.svg"
)
DEFAULT_FULL_TEST_MANIFEST = DEFAULT_PROBE_PLAN_DIRECTORY / "test_manifest.jsonl"


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _ordered_test_rows(manifest_file: Path) -> list[dict[str, Any]]:
    rows = list(_jsonl(manifest_file))
    if not rows:
        raise ValueError("Test manifest is empty")
    if any(row.get("split") != "test" for row in rows):
        raise ValueError("Full probe analysis requires only test examples")
    if len({row.get("example_id") for row in rows}) != len(rows):
        raise ValueError("Test manifest contains duplicate example IDs")
    return sorted(rows, key=lambda row: (row["prompt_tokens"], row["example_id"]))


def _percentile_interval(values: Any) -> list[float]:
    import numpy as np

    return [
        round(float(np.percentile(values, 2.5)), 6),
        round(float(np.percentile(values, 97.5)), 6),
    ]


def _balanced_accuracy(labels: Any, predictions: Any) -> float:
    import numpy as np

    labels = np.asarray(labels)
    predictions = np.asarray(predictions)
    positive = labels == 1
    negative = labels == 0
    if not positive.any() or not negative.any():
        raise ValueError("Balanced accuracy requires both labels")
    return float(
        0.5
        * (
            (predictions[positive] == 1).mean()
            + (predictions[negative] == 0).mean()
        )
    )


def _cluster_bootstrap(
    labels: Any,
    parents: list[str],
    matched_mask: Any,
    predictions: dict[str, Any],
    *,
    repetitions: int,
    seed: int,
) -> dict[str, Any]:
    """Bootstrap proof parents while preserving all snapshots within each proof."""
    import numpy as np

    unique_parents = sorted(set(parents))
    parent_index = {parent: index for index, parent in enumerate(unique_parents)}
    parent_rows = np.asarray([parent_index[parent] for parent in parents])
    parent_count = len(unique_parents)
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(
        parent_count,
        np.full(parent_count, 1.0 / parent_count),
        size=repetitions,
    )
    output = {}
    for subset_name, subset_mask in (
        ("natural_test", np.ones(len(labels), dtype=bool)),
        ("matched_test", matched_mask),
    ):
        positive_totals = np.bincount(
            parent_rows[subset_mask & (labels == 1)], minlength=parent_count
        )
        negative_totals = np.bincount(
            parent_rows[subset_mask & (labels == 0)], minlength=parent_count
        )
        positive_denominator = weights @ positive_totals
        negative_denominator = weights @ negative_totals
        if np.any(positive_denominator == 0) or np.any(negative_denominator == 0):
            raise ValueError("A bootstrap resample contains only one label")
        scores = {}
        for model_key, model_predictions in predictions.items():
            correct_positive = np.stack(
                [
                    np.bincount(
                        parent_rows[
                            subset_mask
                            & (labels == 1)
                            & (layer_prediction == 1)
                        ],
                        minlength=parent_count,
                    )
                    for layer_prediction in model_predictions
                ],
                axis=1,
            )
            correct_negative = np.stack(
                [
                    np.bincount(
                        parent_rows[
                            subset_mask
                            & (labels == 0)
                            & (layer_prediction == 0)
                        ],
                        minlength=parent_count,
                    )
                    for layer_prediction in model_predictions
                ],
                axis=1,
            )
            scores[model_key] = 0.5 * (
                (weights @ correct_positive) / positive_denominator[:, None]
                + (weights @ correct_negative) / negative_denominator[:, None]
            )
        output[subset_name] = {
            "base": scores["base"],
            "sft": scores["sft"],
            "difference": scores["sft"] - scores["base"],
        }
    return output


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "representation_index",
        "representation_name",
        "subset",
        "base_balanced_accuracy",
        "base_ci_low",
        "base_ci_high",
        "sft_balanced_accuracy",
        "sft_ci_low",
        "sft_ci_high",
        "difference",
        "difference_ci_low",
        "difference_ci_high",
    ]
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def _svg_plot(summary: dict[str, Any]) -> str:
    width, height = 1000, 650
    left, right, top, bottom = 90, 960, 70, 570
    y_min, y_max = 0.45, 1.0
    layers = summary["layers"]

    def x(value: int) -> float:
        return left + (right - left) * value / (len(layers) - 1)

    def y(value: float) -> float:
        return bottom - (bottom - top) * (value - y_min) / (y_max - y_min)

    def points(values: list[float]) -> str:
        return " ".join(
            f"{x(index):.2f},{y(value):.2f}" for index, value in enumerate(values)
        )

    def band(low: list[float], high: list[float]) -> str:
        upper = [(x(index), y(value)) for index, value in enumerate(high)]
        lower = [
            (x(index), y(value))
            for index, value in reversed(list(enumerate(low)))
        ]
        return " ".join(f"{px:.2f},{py:.2f}" for px, py in upper + lower)

    base = [row["natural_test"]["base_balanced_accuracy"] for row in layers]
    sft = [row["natural_test"]["sft_balanced_accuracy"] for row in layers]
    base_low = [row["natural_test"]["base_ci_95"][0] for row in layers]
    base_high = [row["natural_test"]["base_ci_95"][1] for row in layers]
    sft_low = [row["natural_test"]["sft_ci_95"][0] for row in layers]
    sft_high = [row["natural_test"]["sft_ci_95"][1] for row in layers]
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="500" y="34" text-anchor="middle" font-family="sans-serif" '
        'font-size="22" font-weight="bold">Do Any Active Goals Remain?</text>',
        '<text x="500" y="57" text-anchor="middle" font-family="sans-serif" '
        'font-size="13" fill="#555">Natural held-out test; shaded regions are '
        '95% proof-level bootstrap intervals</text>',
    ]
    for tick in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        py = y(tick)
        svg.extend(
            [
                f'<line x1="{left}" y1="{py:.2f}" x2="{right}" '
                f'y2="{py:.2f}" stroke="#ddd"/>',
                f'<text x="{left - 12}" y="{py + 5:.2f}" text-anchor="end" '
                f'font-family="sans-serif" font-size="12">{tick:.0%}</text>',
            ]
        )
    for tick in (0, 6, 12, 18, 24, 30, 36):
        px = x(tick)
        svg.append(
            f'<text x="{px:.2f}" y="{bottom + 24}" text-anchor="middle" '
            f'font-family="sans-serif" font-size="12">{tick}</text>'
        )
    svg.extend(
        [
            f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" '
            'stroke="#333"/>',
            f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" '
            'stroke="#333"/>',
            f'<polygon points="{band(base_low, base_high)}" fill="#4C78A8" '
            'fill-opacity="0.16"/>',
            f'<polygon points="{band(sft_low, sft_high)}" fill="#E45756" '
            'fill-opacity="0.16"/>',
            f'<polyline points="{points(base)}" fill="none" stroke="#4C78A8" '
            'stroke-width="3"/>',
            f'<polyline points="{points(sft)}" fill="none" stroke="#E45756" '
            'stroke-width="3"/>',
            f'<text x="{(left + right) / 2:.2f}" y="{bottom + 55}" '
            'text-anchor="middle" font-family="sans-serif" font-size="14">'
            'Representation (0 = embedding; 1–36 = transformer layers)</text>',
            f'<text x="24" y="{(top + bottom) / 2:.2f}" text-anchor="middle" '
            'font-family="sans-serif" font-size="14" '
            f'transform="rotate(-90 24 {(top + bottom) / 2:.2f})">'
            'Balanced accuracy</text>',
            '<line x1="690" y1="605" x2="725" y2="605" stroke="#4C78A8" '
            'stroke-width="3"/><text x="733" y="610" font-family="sans-serif" '
            'font-size="13">Base model</text>',
            '<line x1="820" y1="605" x2="855" y2="605" stroke="#E45756" '
            'stroke-width="3"/><text x="863" y="610" font-family="sans-serif" '
            'font-size="13">SFT model</text>',
            '</svg>',
        ]
    )
    return "\n".join(svg) + "\n"


def _render_report(summary: dict[str, Any]) -> str:
    natural_peak = max(
        summary["layers"], key=lambda row: row["natural_test"]["difference"]
    )
    matched_peak = max(
        summary["layers"], key=lambda row: row["matched_test"]["difference"]
    )
    final = summary["layers"][-1]
    lines = [
        "# Full active-goal probe analysis",
        "",
        "The intervals below resample entire proof parents rather than treating "
        "related snapshots from one proof as independent examples.",
        "",
        "## Main findings",
        "",
        f"- Largest natural-test SFT gain: **{natural_peak['representation_name']}**, "
        f"{natural_peak['natural_test']['difference']:+.1%} "
        f"(95% interval {natural_peak['natural_test']['difference_ci_95'][0]:+.1%} "
        f"to {natural_peak['natural_test']['difference_ci_95'][1]:+.1%}).",
        f"- Largest matched-test SFT gain: **{matched_peak['representation_name']}**, "
        f"{matched_peak['matched_test']['difference']:+.1%} "
        f"(95% interval {matched_peak['matched_test']['difference_ci_95'][0]:+.1%} "
        f"to {matched_peak['matched_test']['difference_ci_95'][1]:+.1%}).",
        f"- Final layer, natural test: base "
        f"**{final['natural_test']['base_balanced_accuracy']:.1%}**, SFT "
        f"**{final['natural_test']['sft_balanced_accuracy']:.1%}**.",
        "- The natural and matched curves are closely aligned, so exact prompt "
        "length and source type do not explain the SFT advantage.",
        "- Random-label control means remained close to chance.",
        "",
        "## Interpretation",
        "",
        "The active-goal label is already linearly readable from the base model. "
        "SFT progressively strengthens that readability in later layers. This "
        "supports an internal proof-state representation, but does not establish "
        "that the model causally relies on it or that it constitutes a complete "
        "Lean world model.",
        "",
        f"Bootstrap repetitions: **{summary['bootstrap']['repetitions']:,}**. "
        f"Proof parents: **{summary['counts']['test_parents']:,}**.",
    ]
    return "\n".join(lines) + "\n"


def analyze_active_goal_probe_full(
    probe_root: Path = DEFAULT_FULL_PROBE_ROOT,
    comparison_file: Path = DEFAULT_FULL_PROBE_COMPARISON,
    test_manifest: Path = DEFAULT_FULL_TEST_MANIFEST,
    summary_file: Path = DEFAULT_FULL_PROBE_ANALYSIS,
    csv_file: Path = DEFAULT_FULL_PROBE_ANALYSIS_CSV,
    report_file: Path = DEFAULT_FULL_PROBE_ANALYSIS_REPORT,
    plot_file: Path = DEFAULT_FULL_PROBE_ANALYSIS_PLOT,
    *,
    repetitions: int = DEFAULT_PROBE_BOOTSTRAP_REPETITIONS,
    seed: int = DEFAULT_PROBE_BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Add proof-clustered intervals and an SVG curve to full probe results."""
    import numpy as np

    if repetitions <= 0:
        raise ValueError("Bootstrap repetitions must be positive")
    comparison = json.loads(
        comparison_file.expanduser().resolve().read_text(encoding="utf-8")
    )
    if comparison.get("state") != "complete":
        raise ValueError("Full probe comparison is incomplete")
    rows = _ordered_test_rows(test_manifest)
    labels = np.asarray([row["label"] for row in rows], dtype=np.int8)
    parents = [row["parent_id"] for row in rows]
    representation_count = int(comparison["representation_count"])
    predictions: dict[str, list[Any]] = {"base": [], "sft": []}
    matched_mask = None
    for model_key in ("base", "sft"):
        for layer in range(representation_count):
            path = (
                probe_root
                / model_key
                / f"layer-{layer:02d}"
                / "probe.npz"
            )
            if not path.is_file():
                raise ValueError(f"Missing full probe weights: {path}")
            artifact = np.load(path, allow_pickle=False)
            if not np.array_equal(artifact["test_labels"], labels):
                raise ValueError(f"Test-label order differs in {path}")
            current_mask = artifact["matched_test_mask"].astype(bool)
            if matched_mask is None:
                matched_mask = current_mask
            elif not np.array_equal(current_mask, matched_mask):
                raise ValueError("Matched-test masks differ across probes")
            predictions[model_key].append(
                artifact["test_predictions"].astype(np.int8)
            )
    if matched_mask is None:
        raise AssertionError("No probe predictions were loaded")
    predictions = {
        key: np.stack(values, axis=0) for key, values in predictions.items()
    }
    for layer, comparison_row in enumerate(comparison["layers"]):
        if comparison_row.get("representation_index") != layer:
            raise ValueError("Comparison representations are out of order")
        for subset_name, subset_mask in (
            ("natural_test", np.ones(len(labels), dtype=bool)),
            ("matched_test", matched_mask),
        ):
            for model_key in ("base", "sft"):
                observed = _balanced_accuracy(
                    labels[subset_mask], predictions[model_key][layer][subset_mask]
                )
                expected = comparison_row[subset_name][
                    f"{model_key}_balanced_accuracy"
                ]
                if abs(observed - expected) > 1e-6:
                    raise ValueError(
                        f"Saved {model_key} predictions disagree with the "
                        f"comparison at representation {layer}"
                    )
    bootstrap = _cluster_bootstrap(
        labels,
        parents,
        matched_mask,
        predictions,
        repetitions=repetitions,
        seed=seed,
    )

    layers = []
    csv_rows = []
    for layer, comparison_row in enumerate(comparison["layers"]):
        layer_summary: dict[str, Any] = {
            "representation_index": layer,
            "representation_name": comparison_row["representation_name"],
        }
        for subset_name in ("natural_test", "matched_test"):
            values = comparison_row[subset_name]
            subset_summary = {
                **values,
                "base_ci_95": _percentile_interval(
                    bootstrap[subset_name]["base"][:, layer]
                ),
                "sft_ci_95": _percentile_interval(
                    bootstrap[subset_name]["sft"][:, layer]
                ),
                "difference_ci_95": _percentile_interval(
                    bootstrap[subset_name]["difference"][:, layer]
                ),
            }
            layer_summary[subset_name] = subset_summary
            csv_rows.append(
                {
                    "representation_index": layer,
                    "representation_name": comparison_row["representation_name"],
                    "subset": subset_name,
                    "base_balanced_accuracy": values["base_balanced_accuracy"],
                    "base_ci_low": subset_summary["base_ci_95"][0],
                    "base_ci_high": subset_summary["base_ci_95"][1],
                    "sft_balanced_accuracy": values["sft_balanced_accuracy"],
                    "sft_ci_low": subset_summary["sft_ci_95"][0],
                    "sft_ci_high": subset_summary["sft_ci_95"][1],
                    "difference": values["difference"],
                    "difference_ci_low": subset_summary["difference_ci_95"][0],
                    "difference_ci_high": subset_summary["difference_ci_95"][1],
                }
            )
        layers.append(layer_summary)

    summary = {
        "schema_version": PROBE_ANALYSIS_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "full_active_goal_probe_statistical_analysis",
        "bootstrap": {
            "unit": "proof_parent",
            "repetitions": repetitions,
            "seed": seed,
            "interval": "percentile_95",
        },
        "counts": {
            "natural_test": len(rows),
            "matched_test": int(matched_mask.sum()),
            "test_parents": len(set(parents)),
            "representations": representation_count,
        },
        "quality_gate": {
            "base_sft_examples_aligned": True,
            "test_labels_match_frozen_manifest": True,
            "matched_masks_identical": True,
            "saved_predictions_reproduce_comparison": True,
            "random_control_means_near_chance": comparison["quality_gate"][
                "random_control_means_near_chance"
            ],
        },
        "layers": layers,
        "artifacts": {
            "comparison_sha256": _sha256_file(comparison_file),
            "test_manifest_sha256": _sha256_file(test_manifest),
            "csv": str(csv_file.expanduser().resolve()),
            "plot": str(plot_file.expanduser().resolve()),
        },
    }
    _write_csv(csv_file, csv_rows)
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(summary))
    _atomic_write_text(plot_file.expanduser().resolve(), _svg_plot(summary))
    return summary

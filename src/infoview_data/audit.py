"""Reproducible quality audit for the extracted positive Mathlib corpus."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import heapq
from itertools import zip_longest
import json
from pathlib import Path
from statistics import fmean
from typing import Any

from infoview_data.annotations import derive_annotations
from infoview_data.shards import (
    DEFAULT_SHARD_OUTPUT,
    _atomic_write_json,
    _atomic_write_text,
    _module_parts,
    load_corpus_manifest,
)
from infoview_data.training import to_training_record
from infoview_data.validation import (
    validate_canonical_records,
    validate_training_records,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AUDIT_JSON = (
    PROJECT_ROOT / "data" / "intermediate" / "positive_dataset_audit" / "summary.json"
)
DEFAULT_AUDIT_REPORT = PROJECT_ROOT / "reports" / "positive_dataset_audit.md"
DEFAULT_AUDIT_SAMPLES = (
    PROJECT_ROOT / "reports" / "positive_dataset_audit_samples.md"
)
AUDIT_SCHEMA_VERSION = "1.0.0"
PERCENTILES = (0, 25, 50, 75, 90, 95, 99, 100)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _distribution(values: list[int]) -> dict[str, int | float]:
    """Return deterministic nearest-rank summaries for integer observations."""
    if not values:
        return {"count": 0}
    ordered = sorted(values)
    result: dict[str, int | float] = {
        "count": len(ordered),
        "mean": round(fmean(ordered), 3),
    }
    for percentile in PERCENTILES:
        index = round((len(ordered) - 1) * percentile / 100)
        result[f"p{percentile}"] = ordered[index]
    return result


def _first_line(message: str) -> str:
    line = message.splitlines()[0] if message else "<EMPTY_MESSAGE>"
    return line if len(line) <= 200 else line[:197] + "..."


def _markdown_fence(value: str, language: str = "") -> str:
    longest = 0
    current = 0
    for character in value:
        if character == "`":
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    fence = "`" * max(4, longest + 1)
    return f"{fence}{language}\n{value}\n{fence}"


@dataclass
class _DeclarationAudit:
    module: str
    area: str
    name: str
    proof_kind: str
    records: int = 0
    token_prefixes: int = 0
    completions: int = 0


@dataclass
class _Accumulator:
    module_to_area: dict[str, str]
    records: int = 0
    cursor_kinds: Counter[str] = field(default_factory=Counter)
    statuses: Counter[str] = field(default_factory=Counter)
    diagnostic_severities: Counter[str] = field(default_factory=Counter)
    records_by_diagnostic_presence: Counter[str] = field(default_factory=Counter)
    normalized_marker_records: Counter[str] = field(default_factory=Counter)
    diagnostic_first_lines: dict[str, Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter)
    )
    state_shapes: Counter[str] = field(default_factory=Counter)
    proof_kinds: Counter[str] = field(default_factory=Counter)
    declaration_kinds: Counter[str] = field(default_factory=Counter)
    goal_counts: Counter[int] = field(default_factory=Counter)
    input_lengths: list[int] = field(default_factory=list)
    target_lengths: list[int] = field(default_factory=list)
    context_lengths: list[int] = field(default_factory=list)
    prefix_lengths: list[int] = field(default_factory=list)
    diagnostic_counts: list[int] = field(default_factory=list)
    module_records: Counter[str] = field(default_factory=Counter)
    area_records: Counter[str] = field(default_factory=Counter)
    area_token_prefixes: Counter[str] = field(default_factory=Counter)
    area_completions: Counter[str] = field(default_factory=Counter)
    record_ids: set[str] = field(default_factory=set)
    duplicate_record_ids: int = 0
    parent_mismatches: int = 0
    declaration_conflicts: int = 0
    projection_mismatches: int = 0
    pair_counts: Counter[str] = field(default_factory=Counter)
    input_counts: Counter[str] = field(default_factory=Counter)
    input_targets: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    target_counts: Counter[str] = field(default_factory=Counter)
    target_examples: dict[str, str] = field(default_factory=dict)
    target_characters_total: int = 0
    longest_targets: list[tuple[int, str, dict[str, Any]]] = field(
        default_factory=list
    )
    context_hashes: set[str] = field(default_factory=set)
    declarations: dict[str, _DeclarationAudit] = field(default_factory=dict)
    samples: dict[tuple[str, str], tuple[str, dict[str, Any]]] = field(
        default_factory=dict
    )

    def add(
        self,
        canonical: dict[str, Any],
        training: dict[str, str],
        area: str,
    ) -> None:
        self.records += 1
        record_id = canonical["id"]
        if record_id in self.record_ids:
            self.duplicate_record_ids += 1
        self.record_ids.add(record_id)

        declaration = canonical["declaration"]
        declaration_id = declaration["id"]
        if canonical["variant"]["parent_id"] != declaration_id:
            self.parent_mismatches += 1
        module = declaration["module"]
        if self.module_to_area.get(module) != area:
            self.declaration_conflicts += 1

        audit = self.declarations.get(declaration_id)
        identity = (
            module,
            area,
            declaration["name"],
            declaration["proof_kind"],
        )
        if audit is None:
            audit = _DeclarationAudit(*identity)
            self.declarations[declaration_id] = audit
            self.proof_kinds[audit.proof_kind] += 1
            self.declaration_kinds[declaration["kind"]] += 1
        elif (audit.module, audit.area, audit.name, audit.proof_kind) != identity:
            self.declaration_conflicts += 1
        audit.records += 1

        cursor_kind = canonical["cursor"]["kind"]
        self.cursor_kinds[cursor_kind] += 1
        if cursor_kind == "completion":
            audit.completions += 1
            self.area_completions[area] += 1
        else:
            audit.token_prefixes += 1
            self.area_token_prefixes[area] += 1

        lean_output = canonical["lean_output"]
        derived = derive_annotations(lean_output)
        self.statuses[derived["status"]] += 1
        goal_count = len(lean_output["goals"])
        errors = sum(
            diagnostic["severity"] == "error"
            for diagnostic in lean_output["diagnostics"]
        )
        if goal_count and errors:
            shape = "goals_with_errors"
        elif goal_count:
            shape = "goals_without_errors"
        elif errors:
            shape = "errors_without_goals"
        else:
            shape = "no_goals_no_errors"
        self.state_shapes[shape] += 1
        self.goal_counts[goal_count] += 1
        self.diagnostic_counts.append(len(lean_output["diagnostics"]))
        present_severities = {
            diagnostic["severity"] for diagnostic in lean_output["diagnostics"]
        }
        if not present_severities:
            self.records_by_diagnostic_presence["none"] += 1
        for severity in present_severities:
            self.records_by_diagnostic_presence[severity] += 1
        for diagnostic in lean_output["diagnostics"]:
            severity = diagnostic["severity"]
            self.diagnostic_severities[severity] += 1
            self.diagnostic_first_lines[severity][_first_line(diagnostic["message"])] += 1

        model_input = training["input"]
        target = training["target"]
        input_hash = _sha256_text(model_input)
        target_hash = _sha256_text(target)
        pair_hash = _sha256_text(input_hash + "\0" + target_hash)
        self.input_counts[input_hash] += 1
        self.input_targets[input_hash].add(target_hash)
        self.target_counts[target_hash] += 1
        self.target_examples.setdefault(target_hash, target)
        self.pair_counts[pair_hash] += 1
        self.target_characters_total += len(target)
        for marker in ("<MISSING_END>", "<EOF_WHITESPACE>"):
            if marker in target:
                self.normalized_marker_records[marker] += 1
        outlier = {
            "record_id": record_id,
            "declaration": declaration["name"],
            "module": module,
            "area": area,
            "cursor_index": canonical["cursor"]["index"],
            "cursor_kind": cursor_kind,
            "goal_count": goal_count,
            "target_characters": len(target),
            "prefix_suffix": canonical["input"]["prefix"][-160:],
        }
        ranked_outlier = (len(target), record_id, outlier)
        if len(self.longest_targets) < 10:
            heapq.heappush(self.longest_targets, ranked_outlier)
        elif ranked_outlier[:2] > self.longest_targets[0][:2]:
            heapq.heapreplace(self.longest_targets, ranked_outlier)

        context = canonical["input"].get("context", "")
        prefix = canonical["input"]["prefix"]
        self.context_hashes.add(_sha256_text(context))
        self.input_lengths.append(len(model_input))
        self.target_lengths.append(len(target))
        self.context_lengths.append(len(context))
        self.prefix_lengths.append(len(prefix))
        self.module_records[module] += 1
        self.area_records[area] += 1

        sample_kind = "completion" if cursor_kind == "completion" else "prefix"
        sample_key = (area, sample_kind)
        rank = _sha256_text(f"positive-audit-sample\0{area}\0{sample_kind}\0{record_id}")
        current = self.samples.get(sample_key)
        if current is None or rank < current[0]:
            self.samples[sample_key] = (
                rank,
                {
                    "area": area,
                    "kind": sample_kind,
                    "record_id": record_id,
                    "declaration_id": declaration_id,
                    "declaration": declaration["name"],
                    "module": module,
                    "cursor_index": canonical["cursor"]["index"],
                    "derived_status": derived["status"],
                    "input": model_input,
                    "target": target,
                },
            )


def _top_counter(counter: Counter[Any], limit: int = 15) -> list[dict[str, Any]]:
    return [
        {"value": value, "count": count}
        for value, count in sorted(
            counter.items(), key=lambda item: (-item[1], str(item[0]))
        )[:limit]
    ]


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error
    return records


def _build_summary(
    accumulator: _Accumulator,
    manifest_name: str,
    manifest_fingerprint: str,
    module_to_area: dict[str, str],
) -> dict[str, Any]:
    declaration_values = list(accumulator.declarations.values())
    completion_issues = sum(item.completions != 1 for item in declaration_values)
    ambiguous_inputs = {
        digest: targets
        for digest, targets in accumulator.input_targets.items()
        if len(targets) > 1
    }
    ambiguous_records = sum(
        accumulator.input_counts[digest] for digest in ambiguous_inputs
    )
    exact_duplicate_pairs = sum(
        count - 1 for count in accumulator.pair_counts.values() if count > 1
    )
    repeated_inputs = sum(
        count - 1 for count in accumulator.input_counts.values() if count > 1
    )

    area_modules: dict[str, set[str]] = defaultdict(set)
    for module, area in module_to_area.items():
        area_modules[area].add(module)
    area_declarations = Counter(item.area for item in declaration_values)
    area_stats = {}
    for area in sorted(area_modules):
        modules = area_modules[area]
        area_stats[area] = {
            "manifest_files": len(modules),
            "files_with_records": sum(accumulator.module_records[module] > 0 for module in modules),
            "declarations": area_declarations[area],
            "token_prefix_records": accumulator.area_token_prefixes[area],
            "completion_records": accumulator.area_completions[area],
            "records": accumulator.area_records[area],
            "record_share": round(accumulator.area_records[area] / accumulator.records, 6),
        }

    blocking_issues = []
    checks = {
        "duplicate_record_ids": accumulator.duplicate_record_ids,
        "variant_parent_mismatches": accumulator.parent_mismatches,
        "declaration_metadata_conflicts": accumulator.declaration_conflicts,
        "canonical_training_projection_mismatches": accumulator.projection_mismatches,
        "declarations_without_exactly_one_completion": completion_issues,
        "ambiguous_model_inputs": len(ambiguous_inputs),
        "records_in_ambiguous_input_groups": ambiguous_records,
    }
    for field in (
        "duplicate_record_ids",
        "variant_parent_mismatches",
        "declaration_metadata_conflicts",
        "canonical_training_projection_mismatches",
        "declarations_without_exactly_one_completion",
        "ambiguous_model_inputs",
    ):
        if checks[field]:
            blocking_issues.append(f"{field}: {checks[field]}")

    top_targets = []
    for digest, count in sorted(
        accumulator.target_counts.items(), key=lambda item: (-item[1], item[0])
    )[:10]:
        target = accumulator.target_examples[digest]
        top_targets.append(
            {
                "sha256": digest,
                "count": count,
                "target": target if len(target) <= 1000 else target[:997] + "...",
            }
        )

    target_length_thresholds = {
        f"at_least_{threshold}_characters": sum(
            length >= threshold for length in accumulator.target_lengths
        )
        for threshold in (10_000, 100_000, 1_000_000)
    }
    goal_count_thresholds = {
        f"at_least_{threshold}_goals": sum(
            frequency
            for count, frequency in accumulator.goal_counts.items()
            if count >= threshold
        )
        for threshold in (10, 100, 1_000)
    }
    longest_targets = [
        item[2]
        for item in sorted(
            accumulator.longest_targets,
            key=lambda item: (-item[0], item[1]),
        )
    ]
    longest_two_characters = sum(
        item["target_characters"] for item in longest_targets[:2]
    )

    error_share = accumulator.statuses["error"] / accumulator.records
    largest_area, largest_area_records = max(
        accumulator.area_records.items(), key=lambda item: item[1]
    )
    review_flags = [
        {
            "kind": "extreme_target_outliers",
            "detail": (
                f"{target_length_thresholds['at_least_1000000_characters']} records "
                "have targets of at least one million characters"
            ),
        },
        {
            "kind": "error_dominated_prefixes",
            "detail": f"{error_share:.1%} of records have a derived error status",
        },
        {
            "kind": "diagnostic_on_every_record",
            "detail": (
                f"{accumulator.records_by_diagnostic_presence['none']} records have no "
                "Lean diagnostics"
            ),
        },
        {
            "kind": "area_imbalance",
            "detail": (
                f"{largest_area} contributes "
                f"{largest_area_records / accumulator.records:.1%} of records"
            ),
        },
    ]

    return {
        "schema_version": AUDIT_SCHEMA_VERSION,
        "dataset": "mathlib_positive",
        "quality_gate": {
            "state": "passed" if not blocking_issues else "failed",
            "blocking_issues": blocking_issues,
        },
        "manifest": {
            "name": manifest_name,
            "fingerprint": manifest_fingerprint,
            "files": len(module_to_area),
            "files_with_records": sum(
                accumulator.module_records[module] > 0 for module in module_to_area
            ),
            "files_without_records": sum(
                accumulator.module_records[module] == 0 for module in module_to_area
            ),
        },
        "counts": {
            "records": accumulator.records,
            "declarations": len(declaration_values),
            "unique_contexts": len(accumulator.context_hashes),
            "cursor_kinds": dict(sorted(accumulator.cursor_kinds.items())),
            "derived_statuses": dict(sorted(accumulator.statuses.items())),
            "state_shapes": dict(sorted(accumulator.state_shapes.items())),
            "proof_kinds": dict(sorted(accumulator.proof_kinds.items())),
            "declaration_kinds": dict(sorted(accumulator.declaration_kinds.items())),
            "diagnostic_severities": dict(
                sorted(accumulator.diagnostic_severities.items())
            ),
            "records_by_diagnostic_presence": dict(
                sorted(accumulator.records_by_diagnostic_presence.items())
            ),
            "normalized_marker_records": dict(
                sorted(accumulator.normalized_marker_records.items())
            ),
            "goal_count_histogram": {
                str(key): value for key, value in sorted(accumulator.goal_counts.items())
            },
        },
        "checks": checks,
        "identity": {
            "unique_inputs": len(accumulator.input_counts),
            "repeated_input_records_beyond_first": repeated_inputs,
            "unique_input_target_pairs": len(accumulator.pair_counts),
            "exact_duplicate_pairs_beyond_first": exact_duplicate_pairs,
            "unique_targets": len(accumulator.target_counts),
            "top_targets": top_targets,
        },
        "lengths_characters": {
            "model_input": _distribution(accumulator.input_lengths),
            "model_target": _distribution(accumulator.target_lengths),
            "source_context": _distribution(accumulator.context_lengths),
            "declaration_prefix": _distribution(accumulator.prefix_lengths),
        },
        "outliers": {
            "target_length_thresholds": target_length_thresholds,
            "goal_count_thresholds": goal_count_thresholds,
            "longest_targets": longest_targets,
            "longest_two_target_character_share": round(
                longest_two_characters / accumulator.target_characters_total, 6
            ),
        },
        "per_declaration": {
            "records": _distribution([item.records for item in declaration_values]),
            "token_prefix_records": _distribution(
                [item.token_prefixes for item in declaration_values]
            ),
        },
        "diagnostics_per_record": _distribution(accumulator.diagnostic_counts),
        "areas": area_stats,
        "largest_modules_by_records": [
            {"module": item["value"], "records": item["count"]}
            for item in _top_counter(accumulator.module_records, 15)
        ],
        "top_diagnostic_first_lines": {
            severity: _top_counter(counter, 15)
            for severity, counter in sorted(accumulator.diagnostic_first_lines.items())
        },
        "sampling": {
            "method": "smallest SHA-256 rank per (area, cursor kind)",
            "sample_count": len(accumulator.samples),
        },
        "review_flags": review_flags,
    }


def _format_distribution(value: dict[str, int | float]) -> str:
    if value["count"] == 0:
        return "no observations"
    return (
        f"mean {value['mean']:,}; median {value['p50']:,}; "
        f"p95 {value['p95']:,}; maximum {value['p100']:,}"
    )


def _render_report(summary: dict[str, Any]) -> str:
    counts = summary["counts"]
    identity = summary["identity"]
    checks = summary["checks"]
    outliers = summary["outliers"]
    markers = counts["normalized_marker_records"]
    no_diagnostics = counts["records_by_diagnostic_presence"].get("none", 0)
    area_order = sorted(
        summary["areas"].items(), key=lambda item: item[1]["record_share"]
    )
    largest_area, largest_area_values = area_order[-1]
    smallest_areas = area_order[: min(2, len(area_order))]
    smallest_names = " and ".join(f"`{name}`" for name, _ in smallest_areas)
    smallest_share = sum(values["record_share"] for _, values in smallest_areas)
    lines = [
        "# Positive dataset quality audit",
        "",
        "This report is generated from the canonical and model-facing files in the "
        "complete positive Mathlib extraction.",
        "",
        "## Outcome",
        "",
        f"**Structural quality gate: {summary['quality_gate']['state'].upper()}**",
        "",
        f"- {counts['records']:,} records from {counts['declarations']:,} completed proofs.",
        f"- {summary['manifest']['files_with_records']:,} of "
        f"{summary['manifest']['files']:,} selected Mathlib files contributed records.",
        f"- {counts['cursor_kinds'].get('token', 0):,} token-prefix records and "
        f"{counts['cursor_kinds'].get('completion', 0):,} dedicated completion records.",
        f"- {counts['unique_contexts']:,} distinct source contexts.",
        "",
        "## Structural and leakage checks",
        "",
        "| Check | Count |",
        "|---|---:|",
    ]
    labels = {
        "duplicate_record_ids": "Duplicate record IDs",
        "variant_parent_mismatches": "Variant/parent mismatches",
        "declaration_metadata_conflicts": "Declaration metadata conflicts",
        "canonical_training_projection_mismatches": "Canonical/training mismatches",
        "declarations_without_exactly_one_completion": "Proofs without exactly one completion",
        "ambiguous_model_inputs": "Identical inputs with conflicting targets",
        "records_in_ambiguous_input_groups": "Records in conflicting-input groups",
    }
    for key, label in labels.items():
        lines.append(f"| {label} | {checks[key]:,} |")
    lines.extend(
        [
            "",
            "The canonical annotations were also re-derived from Lean output, and every "
            "training record was independently reconstructed from its canonical record.",
            "",
            "## Findings requiring sampling decisions",
            "",
            f"- **Extreme targets:** "
            f"{outliers['target_length_thresholds']['at_least_1000000_characters']:,} "
            "records exceed one million target characters. They come from a truncated "
            "repeating tactic and should be filtered or capped before training.",
            f"- **Error-heavy prefixes:** "
            f"{counts['derived_statuses'].get('error', 0) / counts['records']:.1%} "
            "of records have a derived error status. This is a consequence of sampling "
            "after every token, including tokens inside unfinished syntax.",
            f"- **Ubiquitous diagnostics:** {no_diagnostics:,} records have no Lean "
            f"diagnostics. `<MISSING_END>` occurs in "
            f"{markers.get('<MISSING_END>', 0) / counts['records']:.1%} of records and "
            f"`<EOF_WHITESPACE>` in "
            f"{markers.get('<EOF_WHITESPACE>', 0) / counts['records']:.1%}.",
            f"- **Area imbalance:** the largest area, `{largest_area}`, supplies "
            f"{largest_area_values['record_share']:.1%} of all records, while "
            f"{smallest_names} supply {smallest_share:.1%}.",
            f"- **Long-proof weighting:** the median proof contributes "
            f"{summary['per_declaration']['token_prefix_records']['p50']:,} prefixes, "
            f"while the largest contributes "
            f"{summary['per_declaration']['token_prefix_records']['p100']:,}. Collecting "
            "every prefix therefore gives long proofs much more weight.",
            "",
            "These are not extraction failures: they are choices to resolve when creating "
            "the final sampled training set.",
            "",
            "## State composition",
            "",
            "| Derived state | Records | Share |",
            "|---|---:|---:|",
        ]
    )
    for status, count in sorted(
        counts["derived_statuses"].items(), key=lambda item: (-item[1], item[0])
    ):
        lines.append(f"| {status} | {count:,} | {count / counts['records']:.1%} |")
    lines.extend(
        [
            "",
            "These labels are analysis-only. They are never included in model-facing "
            "training records.",
            "",
            "| Lean-output shape | Records | Share |",
            "|---|---:|---:|",
        ]
    )
    for shape, count in sorted(
        counts["state_shapes"].items(), key=lambda item: (-item[1], item[0])
    ):
        lines.append(
            f"| {shape.replace('_', ' ')} | {count:,} | {count / counts['records']:.1%} |"
        )

    lines.extend(
        [
            "",
            "A token prefix can already close a proof; therefore the number of records "
            "with no goals is larger than the number of dedicated completion records. "
            "Errors here usually describe a truncated prefix of an ultimately valid proof, "
            "not a corrupted source theorem.",
            "",
            "## Mathematical-area balance",
            "",
            "| Area | Files used/selected | Proofs | Prefixes | Completions | Records | Share |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for area, values in summary["areas"].items():
        lines.append(
            f"| {area} | {values['files_with_records']}/{values['manifest_files']} | "
            f"{values['declarations']:,} | {values['token_prefix_records']:,} | "
            f"{values['completion_records']:,} | {values['records']:,} | "
            f"{values['record_share']:.1%} |"
        )

    lengths = summary["lengths_characters"]
    per_declaration = summary["per_declaration"]
    lines.extend(
        [
            "",
            "## Size distributions",
            "",
            f"- Model input characters: {_format_distribution(lengths['model_input'])}.",
            f"- Target characters: {_format_distribution(lengths['model_target'])}.",
            f"- Source-context characters: {_format_distribution(lengths['source_context'])}.",
            f"- Current-declaration prefix characters: "
            f"{_format_distribution(lengths['declaration_prefix'])}.",
            f"- Records per proof: {_format_distribution(per_declaration['records'])}.",
            "",
            "These are character counts, not model-token counts; tokenizer-specific "
            "lengths belong in the later model-selection stage.",
            "",
            "### Longest targets",
            "",
            "| Declaration | Cursor | Goals | Target characters |",
            "|---|---:|---:|---:|",
        ]
    )
    for item in outliers["longest_targets"][:10]:
        lines.append(
            f"| `{item['declaration']}` | {item['cursor_index']:,} | "
            f"{item['goal_count']:,} | {item['target_characters']:,} |"
        )
    lines.extend(
        [
            "",
            f"The two largest records alone contain "
            f"{outliers['longest_two_target_character_share']:.1%} of all target "
            "characters in the corpus.",
            "",
            "## Repetition",
            "",
            f"- Unique model inputs: {identity['unique_inputs']:,}.",
            f"- Repeated input occurrences beyond the first: "
            f"{identity['repeated_input_records_beyond_first']:,}.",
            f"- Exact duplicate input/target pairs beyond the first: "
            f"{identity['exact_duplicate_pairs_beyond_first']:,}.",
            f"- Unique targets: {identity['unique_targets']:,}.",
            "",
            "Repeated targets such as `<NO_GOALS>` are expected. Exact duplicate pairs "
            "are reported for later sampling decisions; conflicting targets for one exact "
            "input would fail the quality gate.",
            "",
            "## Largest modules",
            "",
            "| Module | Records |",
            "|---|---:|",
        ]
    )
    for item in summary["largest_modules_by_records"]:
        lines.append(f"| `{item['module']}` | {item['records']:,} |")

    lines.extend(["", "## Most common diagnostic first lines", ""])
    for severity, items in summary["top_diagnostic_first_lines"].items():
        lines.extend([f"### {severity}", "", "| First line | Count |", "|---|---:|"])
        for item in items[:10]:
            escaped = str(item["value"]).replace("|", "\\|")
            lines.append(f"| `{escaped}` | {item['count']:,} |")
        lines.append("")

    lines.extend(
        [
            "## Human inspection sample",
            "",
            "The companion sample report contains one deterministic token-prefix and one "
            "completion record from each mathematical area. The selection is hash-based, "
            "so rerunning the audit on unchanged data selects the same records.",
            "",
        ]
    )
    return "\n".join(lines)


def _render_samples(samples: list[dict[str, Any]]) -> str:
    lines = [
        "# Positive dataset audit samples",
        "",
        "Each entry is an exact model-facing input/target pair. Selection is "
        "deterministic and stratified by mathematical area and cursor kind.",
        "",
    ]
    for index, sample in enumerate(samples, start=1):
        lines.extend(
            [
                f"## {index}. {sample['area']} / {sample['kind']}",
                "",
                f"- Declaration: `{sample['declaration']}`",
                f"- Module: `{sample['module']}`",
                f"- Record ID: `{sample['record_id']}`",
                f"- Cursor index: {sample['cursor_index']}",
                f"- Analysis-only status: `{sample['derived_status']}`",
                "",
                "### Input",
                "",
                _markdown_fence(sample["input"], "lean"),
                "",
                "### Target",
                "",
                _markdown_fence(sample["target"], "text"),
                "",
            ]
        )
    return "\n".join(lines)


def audit_positive_dataset(
    manifest_file: Path,
    shard_root: Path = DEFAULT_SHARD_OUTPUT,
    json_output: Path = DEFAULT_AUDIT_JSON,
    report_output: Path = DEFAULT_AUDIT_REPORT,
    samples_output: Path = DEFAULT_AUDIT_SAMPLES,
) -> dict[str, Any]:
    """Audit every canonical/training pair in an exact extracted manifest."""
    manifest = load_corpus_manifest(manifest_file)
    module_to_area = {entry.module: entry.area for entry in manifest.entries}
    accumulator = _Accumulator(module_to_area)
    root = shard_root.expanduser().resolve()

    for entry in manifest.entries:
        shard = root.joinpath(*_module_parts(entry.module))
        canonical_file = shard / "canonical.jsonl"
        training_file = shard / "training.jsonl"
        if not canonical_file.is_file() or not training_file.is_file():
            raise ValueError(f"Missing canonical or training data for {entry.module}")
        canonical_records = _read_jsonl(canonical_file)
        training_records = _read_jsonl(training_file)
        validate_canonical_records(canonical_records)
        validate_training_records(training_records)
        for index, pair in enumerate(
            zip_longest(canonical_records, training_records), start=1
        ):
            canonical, training = pair
            if canonical is None or training is None:
                raise ValueError(
                    f"Canonical/training length mismatch in {entry.module} at {index}"
                )
            expected = to_training_record(canonical)
            if training != expected:
                accumulator.projection_mismatches += 1
            accumulator.add(canonical, training, entry.area)

    summary = _build_summary(
        accumulator,
        manifest.name,
        manifest.fingerprint,
        module_to_area,
    )
    samples = [
        value[1] for _, value in sorted(accumulator.samples.items())
    ]
    _atomic_write_json(json_output.expanduser().resolve(), summary)
    _atomic_write_text(report_output.expanduser().resolve(), _render_report(summary))
    _atomic_write_text(samples_output.expanduser().resolve(), _render_samples(samples))
    return summary

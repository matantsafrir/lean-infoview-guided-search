"""Deterministically balance an exact corpus manifest across Slurm tasks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from infoview_data.shards import (
    MANIFEST_SCHEMA_VERSION,
    CorpusManifest,
    ManifestEntry,
    _atomic_write_json,
    load_corpus_manifest,
)


PARTITION_PLAN_SCHEMA_VERSION = "1.0.0"


def _load_inventory(
    inventory_file: Path, manifest: CorpusManifest
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    inventory_path = inventory_file.expanduser().resolve()
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    inventory_manifest = inventory.get("manifest", {})
    if inventory_manifest.get("fingerprint") != manifest.fingerprint:
        raise ValueError("Inventory fingerprint does not match the corpus manifest")
    raw_files = inventory.get("files")
    if not isinstance(raw_files, list):
        raise ValueError("Inventory has no file list")
    files_by_module = {}
    for file in raw_files:
        module = file.get("module")
        expected = file.get("expected_prefix_records")
        if not isinstance(module, str) or module in files_by_module:
            raise ValueError("Inventory module names must be unique strings")
        if not isinstance(expected, int) or expected < 0:
            raise ValueError(f"Invalid expected-record count for {module!r}")
        files_by_module[module] = file
    manifest_modules = {entry.module for entry in manifest.entries}
    if set(files_by_module) != manifest_modules:
        missing = sorted(manifest_modules - set(files_by_module))
        unexpected = sorted(set(files_by_module) - manifest_modules)
        raise ValueError(
            f"Inventory module mismatch; missing={missing}, "
            f"unexpected={unexpected}"
        )
    return files_by_module, inventory


def _assign_parts(
    entries: tuple[ManifestEntry, ...],
    files_by_module: dict[str, dict[str, Any]],
    part_count: int,
    per_file_overhead: int,
) -> list[dict[str, Any]]:
    if not 1 <= part_count <= len(entries):
        raise ValueError("Part count must be between one and the number of files")
    if per_file_overhead < 0:
        raise ValueError("Per-file overhead must be nonnegative")
    parts = [
        {
            "index": index,
            "entries": [],
            "expected_records": 0,
            "estimated_work_units": 0,
        }
        for index in range(part_count)
    ]
    ordered = sorted(
        entries,
        key=lambda entry: (
            -(
                files_by_module[entry.module]["expected_prefix_records"]
                + per_file_overhead
            ),
            entry.module,
        ),
    )
    for entry in ordered:
        destination = min(
            parts,
            key=lambda part: (
                part["estimated_work_units"],
                len(part["entries"]),
                part["index"],
            ),
        )
        expected = files_by_module[entry.module]["expected_prefix_records"]
        destination["entries"].append(entry)
        destination["expected_records"] += expected
        destination["estimated_work_units"] += expected + per_file_overhead
    return parts


def write_manifest_parts(
    manifest_file: Path,
    inventory_file: Path,
    output_dir: Path,
    *,
    part_count: int,
    per_file_overhead: int = 200,
) -> dict[str, Any]:
    """Write balanced, nonoverlapping child manifests and an audit plan."""
    manifest = load_corpus_manifest(manifest_file)
    files_by_module, inventory = _load_inventory(inventory_file, manifest)
    parts = _assign_parts(
        manifest.entries, files_by_module, part_count, per_file_overhead
    )
    destination = output_dir.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    width = max(2, len(str(part_count - 1)))
    plan_parts = []
    for part in parts:
        index = part["index"]
        filename = f"part-{index:0{width}d}.json"
        entries = sorted(part["entries"], key=lambda entry: entry.module)
        child = {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "name": f"{manifest.name}_part_{index:0{width}d}_of_{part_count}",
            "files": [entry.to_dict() for entry in entries],
        }
        _atomic_write_json(destination / filename, child)
        plan_parts.append(
            {
                "index": index,
                "manifest": filename,
                "files": len(entries),
                "expected_records": part["expected_records"],
                "estimated_work_units": part["estimated_work_units"],
                "modules": [entry.module for entry in entries],
            }
        )
    expected_total = sum(part["expected_records"] for part in parts)
    inventory_total = inventory["totals"]["expected_prefix_records"]
    if expected_total != inventory_total:
        raise ValueError(
            f"Partition total {expected_total} differs from inventory total "
            f"{inventory_total}"
        )
    plan = {
        "schema_version": PARTITION_PLAN_SCHEMA_VERSION,
        "source_manifest": {
            "file": manifest_file.as_posix(),
            "name": manifest.name,
            "fingerprint": manifest.fingerprint,
            "files": len(manifest.entries),
        },
        "source_inventory": {
            "file": inventory_file.as_posix(),
            "expected_records": inventory_total,
        },
        "part_count": part_count,
        "per_file_overhead": per_file_overhead,
        "parts": plan_parts,
    }
    _atomic_write_json(destination / "plan.json", plan)
    return plan

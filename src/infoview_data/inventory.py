"""Inventory the proposed full Mathlib logic-and-set corpus."""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from infoview_data.context import MATHLIB_ROOT
from infoview_data.extract import LEAN_PROJECT, PROJECT_ROOT
from infoview_data.mathlib_stage2 import THEOREM_KINDS


DEFAULT_INVENTORY_JSON = (
    PROJECT_ROOT / "data" / "intermediate" / "corpus_inventory" / "inventory.json"
)
DEFAULT_INVENTORY_REPORT = PROJECT_ROOT / "reports" / "corpus_inventory.md"
DEFAULT_MANIFEST_INVENTORY_JSON = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "manifest_inventory"
    / "inventory.json"
)
DEFAULT_MANIFEST_INVENTORY_REPORT = (
    PROJECT_ROOT / "reports" / "manifest_inventory.md"
)
CORPUS_ROOTS = (
    MATHLIB_ROOT / "Mathlib" / "Logic",
    MATHLIB_ROOT / "Mathlib" / "Data" / "Set",
)
INVENTORY_BATCH_SIZE = 8


def discover_candidate_files() -> list[tuple[Path, str, str]]:
    """Return every Lean file under the agreed directory-based scope."""
    candidates = []
    for root in CORPUS_ROOTS:
        area = "logic" if root.name == "Logic" else "set"
        for path in root.rglob("*.lean"):
            relative = path.relative_to(MATHLIB_ROOT).with_suffix("")
            module = ".".join(relative.parts)
            candidates.append((path.resolve(), module, area))
    return sorted(candidates, key=lambda item: item[1])


def classify_declaration(declaration: dict[str, Any]) -> str:
    """Apply the Stage 2 eligibility rule to one parsed declaration."""
    if declaration["proofSource"] is None:
        return "no_value"
    if declaration["kind"] not in THEOREM_KINDS:
        return "not_theorem_or_lemma"
    if declaration["name"] is None:
        return "unnamed"
    if not declaration["tokenCount"]:
        raise ValueError(f"Selected proof has no tokens: {declaration['name']}")
    return "selected"


def _line_number(source: bytes, byte_offset: int) -> int:
    return source[:byte_offset].count(b"\n") + 1


def build_inventory_data(
    file_records: list[dict[str, Any]],
    areas_by_module: dict[str, str],
    *,
    title: str = "Proposed logic-and-set corpus inventory",
    scope: list[str] | None = None,
    area_order: list[str] | None = None,
) -> dict[str, Any]:
    """Convert Lean's file records into an auditable corpus inventory."""
    files = []
    total_outcomes: Counter[str] = Counter()
    for file_record in file_records:
        if file_record["hasErrors"]:
            errors = "\n".join(file_record.get("errors", [])) or "no details"
            raise ValueError(
                f"Lean reported errors in {file_record['module']}:\n{errors}"
            )
        source = Path(file_record["path"]).read_bytes()
        outcomes: Counter[str] = Counter()
        selected = []
        for declaration in file_record["declarations"]:
            outcome = classify_declaration(declaration)
            outcomes[outcome] += 1
            total_outcomes[outcome] += 1
            if outcome == "selected":
                selected.append(
                    {
                        "name": declaration["name"],
                        "kind": declaration["kind"],
                        "start_line": _line_number(
                            source, declaration["startByte"]
                        ),
                        "proof_start_byte": declaration["proofStartByte"],
                        "proof_end_byte": declaration["proofEndByte"],
                        "expected_token_prefix_records": declaration["tokenCount"],
                        "expected_completion_records": 1,
                        "expected_prefix_records": declaration["tokenCount"] + 1,
                    }
                )
        files.append(
            {
                "module": file_record["module"],
                "file": "/".join(file_record["module"].split(".")) + ".lean",
                "area": areas_by_module[file_record["module"]],
                "parsed_declarations": len(file_record["declarations"]),
                "selection": dict(sorted(outcomes.items())),
                "eligible_declarations": len(selected),
                "expected_prefix_records": sum(
                    declaration["expected_prefix_records"]
                    for declaration in selected
                ),
                "expected_token_prefix_records": sum(
                    declaration["expected_token_prefix_records"]
                    for declaration in selected
                ),
                "expected_completion_records": len(selected),
                "eligible": selected,
            }
        )

    if area_order is None:
        area_order = list(dict.fromkeys(areas_by_module.values()))
    if set(area_order) != set(areas_by_module.values()):
        raise ValueError("Inventory area order does not cover every candidate area")
    area_stats = {}
    for area in area_order:
        area_files = [file for file in files if file["area"] == area]
        area_stats[area] = {
            "files": len(area_files),
            "eligible_declarations": sum(
                file["eligible_declarations"] for file in area_files
            ),
            "expected_prefix_records": sum(
                file["expected_prefix_records"] for file in area_files
            ),
            "expected_token_prefix_records": sum(
                file["expected_token_prefix_records"] for file in area_files
            ),
            "expected_completion_records": sum(
                file["expected_completion_records"] for file in area_files
            ),
        }
    return {
        "schema_version": "1.0.0",
        "title": title,
        "scope": scope or ["Mathlib.Logic/**", "Mathlib.Data.Set/**"],
        "area_order": area_order,
        "selection_rule": (
            "one named theorem or lemma with any parsed proof-value form"
        ),
        "totals": {
            "files": len(files),
            "parsed_declarations": sum(
                file["parsed_declarations"] for file in files
            ),
            "eligible_declarations": sum(
                file["eligible_declarations"] for file in files
            ),
            "expected_prefix_records": sum(
                file["expected_prefix_records"] for file in files
            ),
            "expected_token_prefix_records": sum(
                file["expected_token_prefix_records"] for file in files
            ),
            "expected_completion_records": sum(
                file["expected_completion_records"] for file in files
            ),
            "selection": dict(sorted(total_outcomes.items())),
        },
        "areas": area_stats,
        "files": sorted(files, key=lambda file: file["module"]),
    }


def render_inventory_report(inventory: dict[str, Any]) -> str:
    """Render a concise Markdown report listing every candidate file."""
    totals = inventory["totals"]
    lines = [
        f"# {inventory['title']}",
        "",
        "This is a size estimate only; no Infoview states were collected.",
        "",
        "## Scope and selection rule",
        "",
        *(f"- Files: {item}." for item in inventory["scope"]),
        "- Proofs: every named theorem or lemma with a parsed proof value.",
        "- Samples: one sample after each proof token, plus one guaranteed "
        "completion sample after every declaration.",
        "",
        "## Totals",
        "",
        f"- Candidate files: **{totals['files']}**",
        f"- Eligible declarations: **{totals['eligible_declarations']}**",
        f"- Expected token-prefix records: "
        f"**{totals['expected_token_prefix_records']}**",
        f"- Expected completion records: "
        f"**{totals['expected_completion_records']}**",
        f"- Expected total records: **{totals['expected_prefix_records']}**",
        "",
        "| Area | Files | Eligible declarations | Expected records |",
        "| --- | ---: | ---: | ---: |",
    ]
    for area in inventory["area_order"]:
        stats = inventory["areas"][area]
        lines.append(
            f"| {area} | {stats['files']} | {stats['eligible_declarations']} "
            f"| {stats['expected_prefix_records']} |"
        )
    lines.extend(
        (
            "",
            "## Files",
            "",
            "| Area | Module | Eligible declarations | Expected records |",
            "| --- | --- | ---: | ---: |",
        )
    )
    for file in inventory["files"]:
        lines.append(
            f"| {file['area']} | `{file['module']}` | "
            f"{file['eligible_declarations']} | "
            f"{file['expected_prefix_records']} |"
        )
    return "\n".join(lines) + "\n"


def build_corpus_inventory(
    json_file: Path = DEFAULT_INVENTORY_JSON,
    report_file: Path = DEFAULT_INVENTORY_REPORT,
) -> dict[str, Any]:
    """Run Lean over all candidate files and write JSON and Markdown inventories."""
    candidates = discover_candidate_files()
    file_records = _scan_candidates(candidates)
    areas_by_module = {module: area for _path, module, area in candidates}
    inventory = build_inventory_data(file_records, areas_by_module)
    _write_inventory(inventory, json_file, report_file)
    return inventory


def _scan_candidates(
    candidates: list[tuple[Path, str, str]],
    progress: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    """Parse exact source candidates with Lean and verify complete coverage."""
    subprocess.run(
        ["lake", "build", "inventory_mathlib"],
        cwd=LEAN_PROJECT,
        check=True,
    )
    file_records = []
    for start in range(0, len(candidates), INVENTORY_BATCH_SIZE):
        batch = candidates[start : start + INVENTORY_BATCH_SIZE]
        payload = [
            {"path": str(path), "module": module}
            for path, module, _area in batch
        ]
        result = subprocess.run(
            ["lake", "exe", "inventory_mathlib"],
            cwd=LEAN_PROJECT,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            modules = ", ".join(module for _path, module, _area in batch)
            details = result.stderr.strip() or "no error text"
            raise RuntimeError(
                f"Mathlib inventory failed with exit code "
                f"{result.returncode} while scanning: {modules}\n{details}"
            )
        batch_records = [
            json.loads(line)
            for line in result.stdout.splitlines()
            if line.strip()
        ]
        if len(batch_records) != len(batch):
            raise ValueError(
                f"Expected {len(batch)} records from inventory batch "
                f"{start // INVENTORY_BATCH_SIZE + 1}, received "
                f"{len(batch_records)}"
            )
        payload_by_module = {item["module"]: item for item in payload}
        for index, record in enumerate(batch_records):
            if not record["hasErrors"]:
                continue
            module = record["module"]
            retry_payload = payload_by_module.get(module)
            if retry_payload is None:
                raise ValueError(
                    f"Lean returned unexpected module {module!r} in inventory "
                    f"batch {start // INVENTORY_BATCH_SIZE + 1}"
                )
            if progress:
                progress(
                    f"Retrying {module} in an isolated Lean process after "
                    "batch-local errors"
                )
            retry = subprocess.run(
                ["lake", "exe", "inventory_mathlib"],
                cwd=LEAN_PROJECT,
                input=json.dumps([retry_payload]),
                text=True,
                capture_output=True,
                check=False,
            )
            if retry.returncode != 0:
                details = retry.stderr.strip() or "no error text"
                raise RuntimeError(
                    f"Isolated Mathlib inventory failed with exit code "
                    f"{retry.returncode} while scanning {module}\n{details}"
                )
            retry_records = [
                json.loads(line)
                for line in retry.stdout.splitlines()
                if line.strip()
            ]
            if len(retry_records) != 1:
                raise ValueError(
                    f"Expected one isolated inventory record for {module}, "
                    f"received {len(retry_records)}"
                )
            batch_records[index] = retry_records[0]
        expected_batch_modules = set(payload_by_module)
        returned_batch_modules = [record["module"] for record in batch_records]
        if len(set(returned_batch_modules)) != len(returned_batch_modules):
            raise ValueError(
                f"Lean returned a duplicate module in inventory batch "
                f"{start // INVENTORY_BATCH_SIZE + 1}"
            )
        if set(returned_batch_modules) != expected_batch_modules:
            missing = sorted(expected_batch_modules - set(returned_batch_modules))
            unexpected = sorted(
                set(returned_batch_modules) - expected_batch_modules
            )
            raise ValueError(
                f"Inventory batch module mismatch; missing={missing}, "
                f"unexpected={unexpected}"
            )
        file_records.extend(batch_records)
        if progress:
            progress(
                f"Inventoried {min(start + len(batch), len(candidates))}/"
                f"{len(candidates)} files"
            )
    if len(file_records) != len(candidates):
        raise ValueError(
            f"Expected {len(candidates)} file records, received {len(file_records)}"
        )
    requested_modules = {module for _path, module, _area in candidates}
    returned_modules = [record["module"] for record in file_records]
    if len(set(returned_modules)) != len(returned_modules):
        raise ValueError("Lean returned a duplicate module in the inventory")
    if set(returned_modules) != requested_modules:
        missing = sorted(requested_modules - set(returned_modules))
        unexpected = sorted(set(returned_modules) - requested_modules)
        raise ValueError(
            f"Inventory module mismatch; missing={missing}, unexpected={unexpected}"
        )
    return file_records


def _write_inventory(
    inventory: dict[str, Any], json_file: Path, report_file: Path
) -> None:
    """Write machine-readable and Markdown views of one inventory."""
    json_destination = json_file.expanduser().resolve()
    json_destination.parent.mkdir(parents=True, exist_ok=True)
    json_destination.write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    report_destination = report_file.expanduser().resolve()
    report_destination.parent.mkdir(parents=True, exist_ok=True)
    report_destination.write_text(
        render_inventory_report(inventory), encoding="utf-8"
    )


def build_manifest_inventory(
    manifest_file: Path,
    json_file: Path = DEFAULT_MANIFEST_INVENTORY_JSON,
    report_file: Path = DEFAULT_MANIFEST_INVENTORY_REPORT,
    *,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Inventory the exact files frozen in a resumable-extraction manifest."""
    from infoview_data.shards import load_corpus_manifest

    manifest = load_corpus_manifest(manifest_file)
    candidates = [
        (entry.path, entry.module, entry.area) for entry in manifest.entries
    ]
    file_records = _scan_candidates(candidates, progress)
    area_order = list(dict.fromkeys(entry.area for entry in manifest.entries))
    inventory = build_inventory_data(
        file_records,
        {entry.module: entry.area for entry in manifest.entries},
        title=f"Manifest corpus inventory: {manifest.name}",
        scope=[
            f"the {len(manifest.entries)} exact files in "
            f"`{manifest_file.as_posix()}` (fingerprint `{manifest.fingerprint}`)"
        ],
        area_order=area_order,
    )
    inventory["manifest"] = {
        "name": manifest.name,
        "fingerprint": manifest.fingerprint,
        "file": manifest_file.as_posix(),
    }
    _write_inventory(inventory, json_file, report_file)
    return inventory

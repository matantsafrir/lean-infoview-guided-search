"""Resumable, file-by-file Mathlib extraction shards."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from infoview_data.context import (
    build_context_catalog,
    extract_context_commands,
)
from infoview_data.extract import LEAN_PROJECT, PROJECT_ROOT
from infoview_data.mathlib_pilot import (
    build_mathlib_prefix_records,
    write_mathlib_dataset,
)
from infoview_data.mathlib_stage2 import (
    select_stage2_declarations,
    summarize_stage2,
    validate_stage2_records,
)


MANIFEST_SCHEMA_VERSION = "1.0.0"
SHARD_STATUS_SCHEMA_VERSION = "1.0.0"
SHARD_PIPELINE_VERSION = "1.1.0"
DEFAULT_SHARD_OUTPUT = PROJECT_ROOT / "data" / "shards" / "mathlib_positive"
ARTIFACT_NAMES = (
    "canonical.jsonl",
    "training.jsonl",
    "contexts.jsonl",
    "declarations.jsonl",
    "summary.json",
)


@dataclass(frozen=True)
class ManifestEntry:
    """One exact Lean source file selected for corpus extraction."""

    module: str
    path: Path
    project_file: str
    area: str

    def to_dict(self) -> dict[str, str]:
        return {
            "module": self.module,
            "file": self.project_file,
            "area": self.area,
        }


@dataclass(frozen=True)
class CorpusManifest:
    """Validated, ordered corpus boundary."""

    name: str
    entries: tuple[ManifestEntry, ...]
    fingerprint: str


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix=f".{path.name}.",
            dir=path.parent,
            delete=False,
        ) as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
            temporary = Path(stream.name)
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    _atomic_write_text(
        path,
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            json.dump(record, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")


def _module_parts(module: str) -> tuple[str, ...]:
    parts = tuple(module.split("."))
    if not parts or any(
        not part or part in {".", ".."} or "/" in part or "\\" in part
        for part in parts
    ):
        raise ValueError(f"Unsafe or invalid Lean module name: {module!r}")
    return parts


def _project_source_path(value: str) -> tuple[Path, str]:
    source = Path(value)
    if source.is_absolute():
        resolved = source.resolve()
    else:
        resolved = (PROJECT_ROOT / source).resolve()
    try:
        relative = resolved.relative_to(PROJECT_ROOT)
    except ValueError as error:
        raise ValueError(f"Manifest source is outside the project: {value}") from error
    if not resolved.is_file() or resolved.suffix != ".lean":
        raise ValueError(f"Manifest source is not a Lean file: {value}")
    return resolved, relative.as_posix()


def load_corpus_manifest(path: Path) -> CorpusManifest:
    """Load an exact file list whose paths are relative to the project root."""
    manifest_path = path.expanduser().resolve()
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise ValueError("Unsupported corpus manifest schema version")
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Corpus manifest needs a nonempty name")
    raw_files = payload.get("files")
    if not isinstance(raw_files, list) or not raw_files:
        raise ValueError("Corpus manifest needs at least one file")

    entries = []
    seen_modules = set()
    seen_paths = set()
    for raw in raw_files:
        if not isinstance(raw, dict):
            raise ValueError("Every manifest file entry must be an object")
        if set(raw) - {"module", "file", "area"}:
            raise ValueError(f"Unexpected manifest file fields: {set(raw)}")
        module = raw.get("module")
        file_value = raw.get("file")
        area = raw.get("area", "unspecified")
        if not isinstance(module, str):
            raise ValueError("Manifest module names must be strings")
        _module_parts(module)
        if not isinstance(file_value, str) or not file_value:
            raise ValueError("Manifest file paths must be nonempty strings")
        if not isinstance(area, str) or not area:
            raise ValueError("Manifest areas must be nonempty strings")
        source, project_file = _project_source_path(file_value)
        if module in seen_modules:
            raise ValueError(f"Duplicate manifest module: {module}")
        if source in seen_paths:
            raise ValueError(f"Duplicate manifest source: {project_file}")
        seen_modules.add(module)
        seen_paths.add(source)
        entries.append(
            ManifestEntry(
                module=module,
                path=source,
                project_file=project_file,
                area=area,
            )
        )

    entries.sort(key=lambda entry: entry.module)
    normalized = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "name": name,
        "files": [entry.to_dict() for entry in entries],
    }
    fingerprint = _sha256_bytes(
        json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()
    )
    return CorpusManifest(name=name, entries=tuple(entries), fingerprint=fingerprint)


def _environment_fingerprint() -> str:
    digest = hashlib.sha256()
    for path in (LEAN_PROJECT / "lean-toolchain", LEAN_PROJECT / "lake-manifest.json"):
        digest.update(path.name.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _shard_directory(output_root: Path, module: str) -> Path:
    return output_root.joinpath(*_module_parts(module))


def _artifact_metadata(path: Path) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "sha256": _sha256_file(path),
        "bytes": path.stat().st_size,
    }
    if path.suffix == ".jsonl":
        with path.open(encoding="utf-8") as stream:
            metadata["records"] = sum(1 for line in stream if line.strip())
    return metadata


def _complete_status_is_valid(
    shard_dir: Path,
    entry: ManifestEntry,
    source_sha256: str,
    environment_sha256: str,
) -> tuple[bool, dict[str, Any] | None]:
    status_path = shard_dir / "status.json"
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False, None
    if (
        status.get("schema_version") != SHARD_STATUS_SCHEMA_VERSION
        or status.get("pipeline_version") != SHARD_PIPELINE_VERSION
        or status.get("state") != "complete"
        or status.get("entry") != entry.to_dict()
        or status.get("source_sha256") != source_sha256
        or status.get("environment_sha256") != environment_sha256
    ):
        return False, status
    artifacts = status.get("artifacts")
    if not isinstance(artifacts, dict) or set(artifacts) != set(ARTIFACT_NAMES):
        return False, status
    for name in ARTIFACT_NAMES:
        artifact = shard_dir / name
        if not artifact.is_file() or artifacts[name] != _artifact_metadata(artifact):
            return False, status
    return True, status


def _base_status(
    entry: ManifestEntry,
    source_sha256: str,
    environment_sha256: str,
) -> dict[str, Any]:
    return {
        "schema_version": SHARD_STATUS_SCHEMA_VERSION,
        "pipeline_version": SHARD_PIPELINE_VERSION,
        "entry": entry.to_dict(),
        "source_sha256": source_sha256,
        "environment_sha256": environment_sha256,
    }


def _build_one_shard(
    entry: ManifestEntry,
    output_root: Path,
    environment_sha256: str,
) -> dict[str, Any]:
    shard_dir = _shard_directory(output_root, entry.module)
    shard_dir.mkdir(parents=True, exist_ok=True)
    source_sha256 = _sha256_file(entry.path)
    status_base = _base_status(entry, source_sha256, environment_sha256)
    _atomic_write_json(shard_dir / "status.json", {**status_base, "state": "running"})

    try:
        file_records = extract_context_commands(
            ((entry.path, entry.module),), build=False
        )
        if len(file_records) != 1 or file_records[0]["module"] != entry.module:
            raise ValueError("Context extractor returned the wrong source module")
        contexts, catalog = build_context_catalog(file_records)
        selected, selection = select_stage2_declarations(catalog)
        contexts_by_id = {context["id"]: context for context in contexts}
        records = build_mathlib_prefix_records(selected, contexts_by_id)
        validate_stage2_records(records, len(selected))

        with tempfile.TemporaryDirectory(prefix=".staging-", dir=shard_dir) as temp:
            staging = Path(temp)
            _write_jsonl(staging / "contexts.jsonl", contexts)
            _write_jsonl(staging / "declarations.jsonl", catalog)
            training_count = write_mathlib_dataset(
                records,
                staging / "canonical.jsonl",
                staging / "training.jsonl",
            )
            if training_count != len(records):
                raise ValueError("Canonical and training shard sizes differ")
            summary = summarize_stage2(records, selection)
            summary.update(
                {
                    "dataset": "mathlib_positive_shard",
                    "manifest_entry": entry.to_dict(),
                }
            )
            (staging / "summary.json").write_text(
                json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True)
                + "\n",
                encoding="utf-8",
            )
            for name in ARTIFACT_NAMES:
                os.replace(staging / name, shard_dir / name)

        artifacts = {
            name: _artifact_metadata(shard_dir / name) for name in ARTIFACT_NAMES
        }
        status = {
            **status_base,
            "state": "complete",
            "selected_declarations": len(selected),
            "token_prefix_records": summary["token_prefix_records"],
            "completion_records": summary["completion_records"],
            "records": len(records),
            "artifacts": artifacts,
        }
        _atomic_write_json(shard_dir / "status.json", status)
        return status
    except Exception as error:
        failed = {
            **status_base,
            "state": "failed",
            "error_type": type(error).__name__,
            "error": str(error),
        }
        _atomic_write_json(shard_dir / "status.json", failed)
        return failed


def build_mathlib_shards(
    manifest_file: Path,
    output_root: Path = DEFAULT_SHARD_OUTPUT,
    *,
    force: bool = False,
    run_summary_file: Path | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Build or resume validated per-file extraction shards."""
    manifest = load_corpus_manifest(manifest_file)
    destination = output_root.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    environment_sha256 = _environment_fingerprint()
    subprocess.run(
        ["lake", "build", "extract_context_commands", "incremental_prefix_extract"],
        cwd=LEAN_PROJECT,
        check=True,
    )

    results = []
    for index, entry in enumerate(manifest.entries, start=1):
        shard_dir = _shard_directory(destination, entry.module)
        source_sha256 = _sha256_file(entry.path)
        valid, previous = _complete_status_is_valid(
            shard_dir, entry, source_sha256, environment_sha256
        )
        if valid and not force:
            result = {
                "module": entry.module,
                "state": "skipped",
                "records": previous["records"],
                "selected_declarations": previous["selected_declarations"],
            }
            if progress:
                progress(
                    f"[{index}/{len(manifest.entries)}] skip {entry.module} "
                    f"({previous['records']} verified records)"
                )
        else:
            if progress:
                progress(f"[{index}/{len(manifest.entries)}] build {entry.module}")
            status = _build_one_shard(entry, destination, environment_sha256)
            result = {
                "module": entry.module,
                "state": status["state"],
            }
            if status["state"] == "complete":
                result.update(
                    {
                        "records": status["records"],
                        "selected_declarations": status["selected_declarations"],
                    }
                )
                if progress:
                    progress(
                        f"[{index}/{len(manifest.entries)}] complete "
                        f"{entry.module} ({status['records']} records)"
                    )
            else:
                result.update(
                    {
                        "error_type": status["error_type"],
                        "error": status["error"],
                    }
                )
                if progress:
                    progress(
                        f"[{index}/{len(manifest.entries)}] failed "
                        f"{entry.module}: {status['error']}"
                    )
        results.append(result)

    failed = sum(result["state"] == "failed" for result in results)
    run_summary = {
        "schema_version": "1.0.0",
        "state": "failed" if failed else "complete",
        "manifest": {
            "name": manifest.name,
            "fingerprint": manifest.fingerprint,
            "files": len(manifest.entries),
        },
        "pipeline_version": SHARD_PIPELINE_VERSION,
        "environment_sha256": environment_sha256,
        "files_built": sum(result["state"] == "complete" for result in results),
        "files_skipped": sum(result["state"] == "skipped" for result in results),
        "files_failed": failed,
        "selected_declarations": sum(
            result.get("selected_declarations", 0) for result in results
        ),
        "records": sum(result.get("records", 0) for result in results),
        "results": results,
    }
    summary_destination = (
        run_summary_file.expanduser().resolve()
        if run_summary_file is not None
        else destination / "run_summary.json"
    )
    _atomic_write_json(summary_destination, run_summary)
    return run_summary


def validate_mathlib_shards(
    manifest_file: Path,
    inventory_file: Path,
    output_root: Path = DEFAULT_SHARD_OUTPUT,
    summary_file: Path | None = None,
) -> dict[str, Any]:
    """Verify exact full-corpus coverage, checksums, and inventory counts."""
    manifest = load_corpus_manifest(manifest_file)
    inventory = json.loads(
        inventory_file.expanduser().resolve().read_text(encoding="utf-8")
    )
    if inventory.get("manifest", {}).get("fingerprint") != manifest.fingerprint:
        raise ValueError("Inventory fingerprint does not match the corpus manifest")
    raw_inventory_files = inventory.get("files")
    if not isinstance(raw_inventory_files, list):
        raise ValueError("Inventory has no file list")
    expected_by_module = {
        file["module"]: file for file in raw_inventory_files
    }
    manifest_modules = {entry.module for entry in manifest.entries}
    if len(expected_by_module) != len(raw_inventory_files):
        raise ValueError("Inventory contains a duplicate module")
    if set(expected_by_module) != manifest_modules:
        raise ValueError("Inventory modules do not match the corpus manifest")

    destination = output_root.expanduser().resolve()
    environment_sha256 = _environment_fingerprint()
    results = []
    for entry in manifest.entries:
        shard_dir = _shard_directory(destination, entry.module)
        valid, status = _complete_status_is_valid(
            shard_dir,
            entry,
            _sha256_file(entry.path),
            environment_sha256,
        )
        issues = []
        expected = expected_by_module[entry.module]
        if not valid or status is None:
            issues.append("missing, incomplete, or checksum-invalid shard")
        else:
            comparisons = {
                "selected_declarations": expected["eligible_declarations"],
                "token_prefix_records": expected[
                    "expected_token_prefix_records"
                ],
                "completion_records": expected["expected_completion_records"],
                "records": expected["expected_prefix_records"],
            }
            for field, expected_value in comparisons.items():
                if status.get(field) != expected_value:
                    issues.append(
                        f"{field}={status.get(field)!r}, expected "
                        f"{expected_value!r}"
                    )
            if status.get("completion_records") != status.get(
                "selected_declarations"
            ):
                issues.append("completion count differs from declaration count")
            if status.get("token_prefix_records", 0) + status.get(
                "completion_records", 0
            ) != status.get("records"):
                issues.append("token and completion counts do not sum to records")
        result: dict[str, Any] = {
            "module": entry.module,
            "state": "invalid" if issues else "valid",
        }
        if issues:
            result["issues"] = issues
        else:
            result.update(
                {
                    "selected_declarations": status["selected_declarations"],
                    "token_prefix_records": status["token_prefix_records"],
                    "completion_records": status["completion_records"],
                    "records": status["records"],
                }
            )
        results.append(result)

    valid_results = [result for result in results if result["state"] == "valid"]
    summary = {
        "schema_version": "1.0.0",
        "state": "complete" if len(valid_results) == len(results) else "failed",
        "manifest": {
            "name": manifest.name,
            "fingerprint": manifest.fingerprint,
            "files": len(manifest.entries),
        },
        "environment_sha256": environment_sha256,
        "files_valid": len(valid_results),
        "files_invalid": len(results) - len(valid_results),
        "selected_declarations": sum(
            result.get("selected_declarations", 0) for result in valid_results
        ),
        "token_prefix_records": sum(
            result.get("token_prefix_records", 0) for result in valid_results
        ),
        "completion_records": sum(
            result.get("completion_records", 0) for result in valid_results
        ),
        "records": sum(result.get("records", 0) for result in valid_results),
        "expected": {
            "selected_declarations": inventory["totals"][
                "eligible_declarations"
            ],
            "token_prefix_records": inventory["totals"][
                "expected_token_prefix_records"
            ],
            "completion_records": inventory["totals"][
                "expected_completion_records"
            ],
            "records": inventory["totals"]["expected_prefix_records"],
        },
        "results": results,
    }
    summary_destination = (
        summary_file.expanduser().resolve()
        if summary_file is not None
        else destination / "validation_summary.json"
    )
    _atomic_write_json(summary_destination, summary)
    return summary

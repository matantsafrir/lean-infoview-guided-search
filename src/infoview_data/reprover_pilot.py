"""Compatibility pilot for using ReProver as a source of Lean attempts.

This module deliberately writes analysis artifacts only.  Its outputs are not
training records and are never merged into the positive dataset automatically.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Callable

from infoview_data.cursorize import (
    PrefixQuery,
    _file_position,
    _normalize_diagnostic,
    _normalize_goal,
    _server_incremental_groups,
)
from infoview_data.extract import LEAN_PROJECT, PROJECT_ROOT
from infoview_data.schema import normalize_metavariable_ids
from infoview_data.shards import (
    DEFAULT_SHARD_OUTPUT,
    _atomic_write_json,
    _atomic_write_text,
    _module_parts,
    _sha256_file,
    load_corpus_manifest,
)
from infoview_data.split import DEFAULT_SPLIT_ASSIGNMENTS


PILOT_SCHEMA_VERSION = "1.0.0"
DEFAULT_REPROVER_MODEL = "kaiyuy/leandojo-lean4-tacgen-byt5-small"
DEFAULT_REPROVER_REVISION = "main"
DEFAULT_REPROVER_SEED = "reprover-compatibility-pilot-v1"
DEFAULT_REPROVER_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "reprover_compatibility_pilot"
)
DEFAULT_REPROVER_CHECKPOINTS = DEFAULT_REPROVER_DIRECTORY / "checkpoints.jsonl"
DEFAULT_REPROVER_PROPOSALS = DEFAULT_REPROVER_DIRECTORY / "proposals.jsonl"
DEFAULT_REPROVER_RESULTS = DEFAULT_REPROVER_DIRECTORY / "results.jsonl"
DEFAULT_REPROVER_SUMMARY = DEFAULT_REPROVER_DIRECTORY / "summary.json"
DEFAULT_REPROVER_REPORT = PROJECT_ROOT / "reports" / "reprover_compatibility_pilot.md"
_UNTRUSTED_PROOF_WORDS = re.compile(r"\b(?:sorry(?:Ax)?|admit)\b", re.IGNORECASE)

GenerationFunction = Callable[
    [list[str], int], tuple[list[list[str]], dict[str, Any]]
]
LeanEvaluationFunction = Callable[
    [list[dict[str, Any]], int], list[dict[str, Any]]
]


def _stable_hash(*parts: object) -> str:
    value = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(value.encode()).hexdigest()


def _short_id(*parts: object) -> str:
    return _stable_hash(*parts)[:20]


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error
    return records


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    lines = [json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records]
    _atomic_write_text(path.expanduser().resolve(), "\n".join(lines) + "\n")


def _load_assignments(
    path: Path, splits: tuple[str, ...]
) -> dict[str, dict[str, Any]]:
    selected_splits = set(splits)
    if not selected_splits or not selected_splits <= {
        "train",
        "validation",
        "test",
    }:
        raise ValueError(f"Invalid split selection: {sorted(selected_splits)}")
    assignments = {}
    for record in _read_jsonl(path):
        parent_id = record.get("parent_id")
        if not isinstance(parent_id, str) or not parent_id:
            raise ValueError("Split assignment is missing a parent ID")
        if parent_id in assignments:
            raise ValueError(f"Duplicate split assignment for {parent_id}")
        if record.get("split") in selected_splits:
            assignments[parent_id] = record
    if not assignments:
        raise ValueError(
            f"No parents found for splits {sorted(selected_splits)}"
        )
    return assignments


def _has_only_unsolved_goal_errors(record: dict[str, Any]) -> bool:
    """Require authoritative evidence that the EOF prefix is unfinished."""
    errors = [
        diagnostic["message"]
        for diagnostic in record["lean_output"]["diagnostics"]
        if diagnostic["severity"] == "error"
    ]
    return bool(errors) and all(
        message.startswith("unsolved goals") for message in errors
    )


def _proof_phase(record: dict[str, Any], last_token_index: int) -> str:
    if record["cursor"]["token_text"] == "by":
        return "start"
    denominator = max(last_token_index, 1)
    fraction = record["cursor"]["index"] / denominator
    if fraction < 0.5:
        return "middle"
    return "late"


def _render_goal(goal: dict[str, Any]) -> str:
    lines = []
    if goal.get("user_name"):
        lines.append(f"case {goal['user_name']}")
    for hypothesis in goal["hypotheses"]:
        names = " ".join(hypothesis["names"])
        if hypothesis.get("value") is None:
            lines.append(f"{names} : {hypothesis['type']}")
        else:
            lines.append(f"{names} : {hypothesis['type']} := {hypothesis['value']}")
    lines.append(f"{goal.get('goal_prefix', '⊢ ')}{goal['target']}")
    return "\n".join(lines)


def _model_state(record: dict[str, Any]) -> str:
    return "\n\n".join(
        _render_goal(goal) for goal in record["lean_output"]["goals"]
    )


def _leading_whitespace(source: bytes, cursor: int) -> str:
    remainder = source[cursor:].decode()
    match = re.match(r"[ \t\r\n]*", remainder)
    if match is None:
        return ""
    return match.group(0)


def _candidate_from_record(
    record: dict[str, Any],
    assignment: dict[str, Any],
    source_file: Path,
    project_file: str,
    source_bytes: bytes,
    source_sha256: str,
    last_token_index: int,
    max_state_characters: int,
    max_state_utf8_bytes: int = 2299,
    require_line_break: bool = True,
) -> dict[str, Any] | None:
    if record["variant"]["kind"] != "base_prefix":
        return None
    goals = record["lean_output"]["goals"]
    if not goals or not _has_only_unsolved_goal_errors(record):
        return None
    state = _model_state(record)
    if (
        not state
        or len(state) > max_state_characters
        or len(state.encode("utf-8")) > max_state_utf8_bytes
    ):
        return None

    cursor = record["cursor"]["file_byte_offset"]
    if not (0 <= cursor <= len(source_bytes)):
        raise ValueError(f"Cursor is outside {source_file}: {cursor}")
    separator = _leading_whitespace(source_bytes, cursor)
    token_text = record["cursor"]["token_text"]
    # A newline indicates that the original next token begins on another proof
    # line.  `by` is also a genuine initial checkpoint in one-line proofs.
    if require_line_break and "\n" not in separator and token_text != "by":
        return None
    if not separator:
        separator = " " if token_text == "by" or not require_line_break else "\n"

    declaration_start = cursor - record["cursor"]["declaration_byte_offset"]
    if declaration_start < 0:
        raise ValueError(f"Invalid declaration offset in {record['id']}")
    return {
        "schema_version": PILOT_SCHEMA_VERSION,
        "checkpoint_id": _short_id("checkpoint", record["id"]),
        "source_record_id": record["id"],
        "parent_id": record["variant"]["parent_id"],
        "split": assignment["split"],
        "area": assignment["area"],
        "phase": _proof_phase(record, last_token_index),
        "declaration": record["declaration"],
        "cursor": record["cursor"],
        "source": {
            "file": project_file,
            "sha256": source_sha256,
            "prefix_sha256": hashlib.sha256(source_bytes[:cursor]).hexdigest(),
            "declaration_start_byte": declaration_start,
            "continuation_separator": separator,
        },
        "model_input": state,
        "original_lean_output": record["lean_output"],
    }


def _balanced_checkpoint_sample(
    candidates: list[dict[str, Any]],
    count: int,
    seed: str,
) -> list[dict[str, Any]]:
    if count <= 0:
        raise ValueError("Checkpoint count must be positive")
    cells: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for candidate in candidates:
        cells[(candidate["area"], candidate["phase"])].append(candidate)
    for cell, values in cells.items():
        values.sort(
            key=lambda record: (
                _stable_hash(seed, cell[0], cell[1], record["checkpoint_id"]),
                record["checkpoint_id"],
            )
        )

    positions = {cell: 0 for cell in cells}
    selected = []
    selected_parents = set()
    ordered_cells = sorted(cells)
    while len(selected) < count:
        made_progress = False
        for cell in ordered_cells:
            values = cells[cell]
            position = positions[cell]
            while (
                position < len(values)
                and values[position]["parent_id"] in selected_parents
            ):
                position += 1
            positions[cell] = position
            if position >= len(values):
                continue
            candidate = values[position]
            positions[cell] += 1
            selected.append(candidate)
            selected_parents.add(candidate["parent_id"])
            made_progress = True
            if len(selected) == count:
                break
        if not made_progress:
            break
    if len(selected) != count:
        raise ValueError(
            f"Requested {count} checkpoints but only {len(selected)} eligible "
            "training theorems were available"
        )
    return selected


def _capped_random_checkpoint_sample(
    candidates: list[dict[str, Any]],
    required: list[dict[str, Any]],
    max_per_parent: int,
    seed: str,
) -> list[dict[str, Any]]:
    """Choose up to a fixed number per parent without semantic preferences."""
    if max_per_parent <= 0:
        raise ValueError("Per-parent checkpoint limit must be positive")
    required_ids = {checkpoint["checkpoint_id"] for checkpoint in required}
    required_counts = Counter(checkpoint["parent_id"] for checkpoint in required)
    if any(count > max_per_parent for count in required_counts.values()):
        raise ValueError("Required checkpoints exceed the per-parent limit")

    by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for candidate in candidates:
        if candidate["checkpoint_id"] not in required_ids:
            by_parent[candidate["parent_id"]].append(candidate)

    selected = []
    for parent_id in sorted(by_parent):
        slots = max_per_parent - required_counts.get(parent_id, 0)
        if slots <= 0:
            continue
        ordered = sorted(
            by_parent[parent_id],
            key=lambda candidate: (
                _stable_hash(seed, parent_id, candidate["checkpoint_id"]),
                candidate["checkpoint_id"],
            ),
        )
        selected.extend(ordered[:slots])
    return selected


def prepare_reprover_checkpoints(
    manifest_file: Path,
    shard_root: Path = DEFAULT_SHARD_OUTPUT,
    assignments_file: Path = DEFAULT_SPLIT_ASSIGNMENTS,
    output_file: Path = DEFAULT_REPROVER_CHECKPOINTS,
    *,
    count: int | None = 100,
    seed: str = DEFAULT_REPROVER_SEED,
    max_state_characters: int = 4000,
    max_state_utf8_bytes: int = 2299,
    splits: tuple[str, ...] = ("train",),
    required_checkpoints_file: Path | None = None,
    additional_output_file: Path | None = None,
    max_per_parent: int | None = None,
    require_line_break: bool = True,
) -> list[dict[str, Any]]:
    """Select balanced, valid open-goal checkpoints from assigned parents."""
    manifest = load_corpus_manifest(manifest_file)
    assignments = _load_assignments(assignments_file, splits)
    candidates = []
    root = shard_root.expanduser().resolve()

    for entry in manifest.entries:
        module_parents = {
            parent_id: assignment
            for parent_id, assignment in assignments.items()
            if assignment["module"] == entry.module
        }
        if not module_parents:
            continue
        canonical_file = root.joinpath(*_module_parts(entry.module), "canonical.jsonl")
        if not canonical_file.is_file():
            raise ValueError(f"Missing canonical shard for {entry.module}")
        by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for record in _read_jsonl(canonical_file):
            parent_id = record["variant"]["parent_id"]
            if parent_id in module_parents:
                by_parent[parent_id].append(record)

        source_bytes = entry.path.read_bytes()
        source_sha256 = _sha256_file(entry.path)
        for parent_id, records in by_parent.items():
            token_records = [
                record
                for record in records
                if record["cursor"]["kind"] == "token"
            ]
            if not token_records:
                continue
            last_token_index = max(record["cursor"]["index"] for record in token_records)
            for record in token_records:
                candidate = _candidate_from_record(
                    record,
                    module_parents[parent_id],
                    entry.path,
                    entry.project_file,
                    source_bytes,
                    source_sha256,
                    last_token_index,
                    max_state_characters,
                    max_state_utf8_bytes,
                    require_line_break,
                )
                if candidate is not None:
                    candidates.append(candidate)

    candidates_by_record = {
        candidate["source_record_id"]: candidate for candidate in candidates
    }
    eligible_parents = {candidate["parent_id"] for candidate in candidates}
    required = []
    required_parents = set()
    if required_checkpoints_file is not None:
        for checkpoint in _read_jsonl(required_checkpoints_file):
            source_record_id = checkpoint.get("source_record_id")
            candidate = candidates_by_record.get(source_record_id)
            if candidate is None:
                raise ValueError(
                    "Required checkpoint is no longer eligible: "
                    f"{checkpoint.get('checkpoint_id')}"
                )
            if (
                checkpoint.get("checkpoint_id") != candidate["checkpoint_id"]
                or checkpoint.get("parent_id") != candidate["parent_id"]
                or checkpoint.get("split") != candidate["split"]
                or checkpoint.get("source", {}).get("prefix_sha256")
                != candidate["source"]["prefix_sha256"]
            ):
                raise ValueError(
                    "Required checkpoint differs from the current canonical data: "
                    f"{checkpoint.get('checkpoint_id')}"
                )
            if checkpoint["parent_id"] in required_parents:
                raise ValueError("Required checkpoints contain a duplicate parent")
            required.append(checkpoint)
            required_parents.add(checkpoint["parent_id"])

    if max_per_parent is not None:
        if count is not None:
            raise ValueError("Use either a total count or a per-parent limit, not both")
        additional = _capped_random_checkpoint_sample(
            candidates, required, max_per_parent, seed
        )
    else:
        target_count = len(eligible_parents) if count is None else count
        if target_count < len(required):
            raise ValueError(
                f"Requested {target_count} checkpoints but {len(required)} are required"
            )
        remaining_candidates = [
            candidate
            for candidate in candidates
            if candidate["parent_id"] not in required_parents
        ]
        additional_count = target_count - len(required)
        additional = (
            _balanced_checkpoint_sample(remaining_candidates, additional_count, seed)
            if additional_count
            else []
        )
    checkpoints = required + additional
    for checkpoint in additional:
        checkpoint["selection"] = {
            "method": (
                "fixed_seed_random_per_parent"
                if max_per_parent is not None
                else "balanced_area_and_proof_phase_sha256_rank"
            ),
            "seed": seed,
            "max_state_characters": max_state_characters,
            "max_state_utf8_bytes": max_state_utf8_bytes,
            "splits": sorted(set(splits)),
            "required_parent_count": len(required),
            "max_per_parent": max_per_parent,
            "require_line_break": require_line_break,
        }
    _write_jsonl(output_file, checkpoints)
    if additional_output_file is not None:
        _write_jsonl(additional_output_file, additional)
    return checkpoints


def _default_reprover_generation(
    states: list[str],
    candidates_per_state: int,
    *,
    model_name: str,
    revision: str,
    batch_size: int,
    device_name: str,
    max_input_tokens: int,
    max_new_tokens: int,
    generation_method: str,
    temperature: float,
    top_p: float,
    seed: int,
    progress: Callable[[str], None] | None,
) -> tuple[list[list[str]], dict[str, Any]]:
    try:
        import torch
        import transformers
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    except ImportError as error:
        raise RuntimeError(
            "ReProver dependencies are missing. Install the project with "
            "`pip install -e '.[reprover]'`."
        ) from error

    if device_name == "auto":
        if torch.cuda.is_available():
            device_name = "cuda"
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            device_name = "mps"
        else:
            device_name = "cpu"

    if progress:
        progress(f"Loading {model_name} ({revision}) on {device_name}")
    tokenizer = AutoTokenizer.from_pretrained(model_name, revision=revision)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_name, revision=revision)
    model.to(device_name)
    model.eval()

    if generation_method not in {"beam", "sample"}:
        raise ValueError(f"Unknown ReProver generation method: {generation_method}")
    if temperature <= 0:
        raise ValueError("Sampling temperature must be positive")
    if not 0 < top_p <= 1:
        raise ValueError("Sampling top_p must be in (0, 1]")
    if generation_method == "sample":
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)

    generated: list[list[str]] = []
    for offset in range(0, len(states), batch_size):
        batch = states[offset : offset + batch_size]
        encoded = tokenizer(
            batch,
            return_tensors="pt",
            padding=True,
            truncation=False,
        )
        input_lengths = encoded["attention_mask"].sum(dim=1).tolist()
        if max(input_lengths) > max_input_tokens:
            raise ValueError(
                "A complete ReProver input exceeds the configured token limit; "
                "the pilot refuses to truncate proof states silently"
            )
        encoded = {key: value.to(device_name) for key, value in encoded.items()}
        generation_arguments: dict[str, Any] = {
            "max_new_tokens": max_new_tokens,
            "num_return_sequences": candidates_per_state,
        }
        if generation_method == "beam":
            generation_arguments.update(
                {
                    "num_beams": candidates_per_state,
                    "do_sample": False,
                    "length_penalty": 0.0,
                    "early_stopping": False,
                }
            )
        else:
            generation_arguments.update(
                {
                    "num_beams": 1,
                    "do_sample": True,
                    "temperature": temperature,
                    "top_p": top_p,
                }
            )
        with torch.inference_mode():
            output_ids = model.generate(**encoded, **generation_arguments)
        decoded = tokenizer.batch_decode(output_ids, skip_special_tokens=True)
        for index in range(len(batch)):
            start = index * candidates_per_state
            generated.append(decoded[start : start + candidates_per_state])
        if progress:
            progress(f"Generated tactics for {min(offset + len(batch), len(states))}/{len(states)} states")

    resolved_revision = getattr(model.config, "_commit_hash", None)
    return generated, {
        "name": model_name,
        "requested_revision": revision,
        "resolved_revision": resolved_revision,
        "device": device_name,
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "generation": {
            "method": (
                "deterministic_beam_search"
                if generation_method == "beam"
                else "seeded_nucleus_sampling"
            ),
            "candidates_per_state": candidates_per_state,
            "batch_size": batch_size,
            "max_input_tokens": max_input_tokens,
            "max_new_tokens": max_new_tokens,
            "temperature": temperature if generation_method == "sample" else None,
            "top_p": top_p if generation_method == "sample" else None,
            "seed": seed if generation_method == "sample" else None,
        },
    }


def _clean_reprover_tactic(raw_tactic: str) -> str:
    # ReProver's official interface documents these as premise-name markers that
    # must be removed before sending a tactic to Lean.
    tactic = raw_tactic.replace("<a>", "").replace("</a>", "").strip()
    # Lean accepts `sorry` and `admit` with only a warning. They must never be
    # treated as genuine proof-search candidates or successful proofs.
    if _UNTRUSTED_PROOF_WORDS.search(tactic):
        return ""
    return tactic


def generate_reprover_proposals(
    checkpoints_file: Path = DEFAULT_REPROVER_CHECKPOINTS,
    output_file: Path = DEFAULT_REPROVER_PROPOSALS,
    *,
    model_name: str = DEFAULT_REPROVER_MODEL,
    revision: str = DEFAULT_REPROVER_REVISION,
    candidates_per_state: int = 5,
    batch_size: int = 4,
    device: str = "auto",
    max_input_tokens: int = 2300,
    max_new_tokens: int = 128,
    generation_method: str = "beam",
    temperature: float = 1.0,
    top_p: float = 0.95,
    seed: int = 0,
    proposal_namespace: str | None = None,
    generator: GenerationFunction | None = None,
    progress: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    """Generate ranked ReProver proposals for every checkpoint."""
    checkpoints = _read_jsonl(checkpoints_file)
    if not checkpoints:
        raise ValueError("The checkpoint file is empty")
    states = [checkpoint["model_input"] for checkpoint in checkpoints]
    if generator is None:
        generated, model_metadata = _default_reprover_generation(
            states,
            candidates_per_state,
            model_name=model_name,
            revision=revision,
            batch_size=batch_size,
            device_name=device,
            max_input_tokens=max_input_tokens,
            max_new_tokens=max_new_tokens,
            generation_method=generation_method,
            temperature=temperature,
            top_p=top_p,
            seed=seed,
            progress=progress,
        )
    else:
        generated, model_metadata = generator(states, candidates_per_state)
    if len(generated) != len(checkpoints):
        raise ValueError("Generator returned the wrong number of state batches")

    proposals = []
    for checkpoint, tactics in zip(checkpoints, generated, strict=True):
        if len(tactics) != candidates_per_state:
            raise ValueError("Generator returned the wrong number of tactics")
        seen = set()
        for rank, raw_tactic in enumerate(tactics, start=1):
            tactic = _clean_reprover_tactic(raw_tactic)
            duplicate = tactic in seen
            seen.add(tactic)
            proposals.append(
                {
                    "schema_version": PILOT_SCHEMA_VERSION,
                    "proposal_id": _short_id(
                        "proposal",
                        *(
                            (checkpoint["checkpoint_id"], rank, raw_tactic)
                            if proposal_namespace is None
                            else (
                                proposal_namespace,
                                checkpoint["checkpoint_id"],
                                rank,
                                raw_tactic,
                            )
                        ),
                    ),
                    "checkpoint_id": checkpoint["checkpoint_id"],
                    "parent_id": checkpoint["parent_id"],
                    "rank": rank,
                    "raw_tactic": raw_tactic,
                    "tactic": tactic,
                    "duplicate_within_checkpoint": duplicate,
                    "model": model_metadata,
                    "proposal_namespace": proposal_namespace,
                }
            )
    _write_jsonl(output_file, proposals)
    return proposals


def _normalize_attempt_response(
    raw_diagnostics: list[Any],
    raw_goals: list[Any],
    source_bytes: bytes,
    declaration_start: int,
) -> dict[str, Any]:
    declaration_line, declaration_column = _file_position(
        source_bytes, declaration_start
    )
    declaration_position = (declaration_line - 1, declaration_column)
    diagnostics = [
        _normalize_diagnostic(item).to_dict()
        for item in raw_diagnostics
        if (
            item["range"]["start"]["line"],
            item["range"]["start"]["character"],
        )
        >= declaration_position
    ]
    goals = [_normalize_goal(goal).to_lean_dict() for goal in raw_goals]
    return normalize_metavariable_ids({"goals": goals, "diagnostics": diagnostics})


def _evaluate_lean_batch(batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Evaluate one batch, recursively isolating any server-level failure."""
    queries = []
    for attempt in batch:
        source_bytes = attempt["_source_bytes"]
        queries.append(
            PrefixQuery(
                declaration={},
                source_bytes=source_bytes,
                declaration_start=attempt["_declaration_start"],
                declaration_end=len(source_bytes),
                declaration_id=attempt["proposal_id"],
                token_index=0,
                token=None,
                cursor_byte=len(source_bytes),
                cursor_kind="completion",
            )
        )
    try:
        responses = _server_incremental_groups(
            [[query] for query in queries], LEAN_PROJECT
        )
    except Exception as error:  # Preserve a failed pilot attempt for analysis.
        if len(batch) == 1:
            return [{"system_error": f"{type(error).__name__}: {error}"}]
        middle = len(batch) // 2
        return _evaluate_lean_batch(batch[:middle]) + _evaluate_lean_batch(batch[middle:])
    return [
        {
            "lean_output": _normalize_attempt_response(
                diagnostics,
                goals,
                attempt["_source_bytes"],
                attempt["_declaration_start"],
            )
        }
        for attempt, (diagnostics, goals) in zip(batch, responses, strict=True)
    ]


def _default_lean_evaluation(
    attempts: list[dict[str, Any]],
    batch_size: int,
) -> list[dict[str, Any]]:
    if os.environ.get("INFOVIEW_SKIP_LEAN_BUILD") == "1":
        executable = LEAN_PROJECT / ".lake" / "build" / "bin" / "incremental_prefix_extract"
        if not executable.is_file():
            raise ValueError(
                "INFOVIEW_SKIP_LEAN_BUILD=1 but incremental_prefix_extract is missing"
            )
    else:
        subprocess.run(
            ["lake", "build", "incremental_prefix_extract"],
            cwd=LEAN_PROJECT,
            check=True,
        )

    by_source: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    for index, attempt in enumerate(attempts):
        by_source[attempt.get("_source_file", "")].append((index, attempt))
    batches: list[tuple[list[int], list[dict[str, Any]]]] = []
    for source_file in sorted(by_source):
        source_attempts = by_source[source_file]
        for offset in range(0, len(source_attempts), batch_size):
            chunk = source_attempts[offset : offset + batch_size]
            batches.append(
                ([index for index, _ in chunk], [attempt for _, attempt in chunk])
            )
    requested_workers = int(os.environ.get("INFOVIEW_LEAN_WORKERS", "4"))
    workers = min(max(requested_workers, 1), len(batches))
    print(
        f"Checking {len(attempts)} proposals in {len(batches)} Lean batches "
        f"from {len(by_source)} source files with {workers} workers",
        flush=True,
    )
    results_by_attempt: list[dict[str, Any] | None] = [None] * len(attempts)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_evaluate_lean_batch, batch): indices
            for indices, batch in batches
        }
        completed = 0
        for future in as_completed(futures):
            indices = futures[future]
            batch_results = future.result()
            if len(indices) != len(batch_results):
                raise ValueError("Lean batch returned the wrong number of responses")
            for index, result in zip(indices, batch_results, strict=True):
                results_by_attempt[index] = result
            completed += 1
            print(
                f"Lean evaluation completed {completed}/{len(batches)} batches",
                flush=True,
            )
    if any(result is None for result in results_by_attempt):
        raise ValueError("Lean evaluation left proposals without responses")
    return [result for result in results_by_attempt if result is not None]


_SYNTAX_PATTERNS = (
    "unexpected token",
    "unexpected end of input",
    "unexpected identifier",
    "expected token",
    "expected term",
    "expected tactic",
    "parser error",
)
_UNKNOWN_PATTERNS = (
    "unknown identifier",
    "unknown tactic",
    "unknown constant",
    "unknown parser",
)


def classify_attempt(
    tactic: str,
    lean_output: dict[str, Any] | None,
    system_error: str | None = None,
) -> dict[str, Any]:
    """Derive analysis-only outcome labels from Lean's exact response."""
    if system_error is not None:
        return {"category": "system_error", "reason": system_error}
    if lean_output is None:
        raise ValueError("A checked attempt needs Lean output or a system error")
    if not tactic:
        return {"category": "invalid_syntax", "reason": "empty model output"}

    has_unsolved_goals = any(
        diagnostic["severity"] == "error"
        and diagnostic["message"].startswith("unsolved goals")
        for diagnostic in lean_output["diagnostics"]
    )
    errors = [
        diagnostic["message"]
        for diagnostic in lean_output["diagnostics"]
        if diagnostic["severity"] == "error"
        and not diagnostic["message"].startswith("unsolved goals")
    ]
    lowered = "\n".join(errors).lower()
    if any(pattern in lowered for pattern in _SYNTAX_PATTERNS):
        category = "invalid_syntax"
    elif any(pattern in lowered for pattern in _UNKNOWN_PATTERNS):
        category = "unknown_name_or_tactic"
    elif errors:
        category = "recognized_tactic_failure"
    elif lean_output["goals"] or has_unsolved_goals:
        category = "accepted_with_open_goals"
    else:
        category = "accepted_closed_goal"
    return {
        "category": category,
        "substantive_error_count": len(errors),
        "has_unsolved_goals_diagnostic": has_unsolved_goals,
    }


def _build_attempt(
    checkpoint: dict[str, Any], proposal: dict[str, Any]
) -> dict[str, Any]:
    source_path = (PROJECT_ROOT / checkpoint["source"]["file"]).resolve()
    if not source_path.is_file():
        raise ValueError(f"Missing original Lean source: {source_path}")
    if _sha256_file(source_path) != checkpoint["source"]["sha256"]:
        raise ValueError(f"Lean source changed since checkpoint selection: {source_path}")
    source = source_path.read_bytes()
    cursor = checkpoint["cursor"]["file_byte_offset"]
    prefix = source[:cursor]
    if hashlib.sha256(prefix).hexdigest() != checkpoint["source"]["prefix_sha256"]:
        raise ValueError(f"Lean source prefix changed for {checkpoint['checkpoint_id']}")
    addition = (
        checkpoint["source"]["continuation_separator"] + proposal["tactic"]
    ).encode()
    attempted_source = prefix + addition
    return {
        **proposal,
        "checkpoint": checkpoint,
        "attempted_source_sha256": hashlib.sha256(attempted_source).hexdigest(),
        "_source_bytes": attempted_source,
        "_declaration_start": checkpoint["source"]["declaration_start_byte"],
        "_source_file": checkpoint["source"]["file"],
    }


def evaluate_reprover_proposals(
    checkpoints_file: Path = DEFAULT_REPROVER_CHECKPOINTS,
    proposals_file: Path = DEFAULT_REPROVER_PROPOSALS,
    results_file: Path = DEFAULT_REPROVER_RESULTS,
    summary_file: Path = DEFAULT_REPROVER_SUMMARY,
    report_file: Path = DEFAULT_REPROVER_REPORT,
    *,
    lean_batch_size: int = 20,
    evaluator: LeanEvaluationFunction | None = None,
) -> dict[str, Any]:
    """Check every proposal in current Lean and write analysis-only outputs."""
    checkpoints = {
        checkpoint["checkpoint_id"]: checkpoint
        for checkpoint in _read_jsonl(checkpoints_file)
    }
    proposals = _read_jsonl(proposals_file)
    attempts = []
    for proposal in proposals:
        checkpoint = checkpoints.get(proposal["checkpoint_id"])
        if checkpoint is None:
            raise ValueError(
                f"Proposal references unknown checkpoint {proposal['checkpoint_id']}"
            )
        if checkpoint["parent_id"] != proposal["parent_id"]:
            raise ValueError("Proposal parent does not match its checkpoint")
        attempts.append(_build_attempt(checkpoint, proposal))

    evaluate = evaluator or _default_lean_evaluation
    evaluated = evaluate(attempts, lean_batch_size)
    if len(evaluated) != len(attempts):
        raise ValueError("Lean evaluator returned the wrong number of responses")

    results = []
    lean_environment = {
        "toolchain": (LEAN_PROJECT / "lean-toolchain")
        .read_text(encoding="utf-8")
        .strip(),
        "mathlib_revision": _mathlib_revision(),
    }
    for attempt, response in zip(attempts, evaluated, strict=True):
        lean_output = response.get("lean_output")
        system_error = response.get("system_error")
        checkpoint = attempt["checkpoint"]
        results.append(
            {
                "schema_version": PILOT_SCHEMA_VERSION,
                "proposal_id": attempt["proposal_id"],
                "checkpoint_id": attempt["checkpoint_id"],
                "parent_id": attempt["parent_id"],
                "rank": attempt["rank"],
                "raw_tactic": attempt["raw_tactic"],
                "tactic": attempt["tactic"],
                "duplicate_within_checkpoint": attempt["duplicate_within_checkpoint"],
                "model": attempt["model"],
                "declaration": checkpoint["declaration"],
                "area": checkpoint["area"],
                "phase": checkpoint["phase"],
                "model_input": checkpoint["model_input"],
                "attempted_source_sha256": attempt["attempted_source_sha256"],
                "lean_environment": lean_environment,
                "lean_output": lean_output,
                "system_error": system_error,
            }
        )
    _write_jsonl(results_file, results)
    return reanalyze_reprover_results(
        checkpoints_file,
        proposals_file,
        results_file,
        summary_file,
        report_file,
    )


def reanalyze_reprover_results(
    checkpoints_file: Path = DEFAULT_REPROVER_CHECKPOINTS,
    proposals_file: Path = DEFAULT_REPROVER_PROPOSALS,
    results_file: Path = DEFAULT_REPROVER_RESULTS,
    summary_file: Path = DEFAULT_REPROVER_SUMMARY,
    report_file: Path = DEFAULT_REPROVER_REPORT,
) -> dict[str, Any]:
    """Rebuild analysis labels and reports from preserved Lean responses."""
    checkpoint_records = _read_jsonl(checkpoints_file)
    checkpoints = {
        checkpoint["checkpoint_id"]: checkpoint
        for checkpoint in checkpoint_records
    }
    proposals = _read_jsonl(proposals_file)
    results = _read_jsonl(results_file)
    if len(results) != len(proposals):
        raise ValueError("ReProver results and proposals have different lengths")
    if [result["proposal_id"] for result in results] != [
        proposal["proposal_id"] for proposal in proposals
    ]:
        raise ValueError("ReProver results do not match proposal order")
    for result in results:
        if result["checkpoint_id"] not in checkpoints:
            raise ValueError(
                f"Result references unknown checkpoint {result['checkpoint_id']}"
            )
        result["analysis"] = classify_attempt(
            result["tactic"], result.get("lean_output"), result.get("system_error")
        )
    _write_jsonl(results_file, results)
    summary = _summarize_results(
        checkpoint_records,
        proposals,
        results,
        checkpoints_file,
        proposals_file,
        results_file,
    )
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(summary, results))
    return summary


def _mathlib_revision() -> str:
    manifest = json.loads((LEAN_PROJECT / "lake-manifest.json").read_text(encoding="utf-8"))
    for package in manifest["packages"]:
        if package.get("name") == "mathlib":
            return package["rev"]
    raise ValueError("Mathlib revision is missing from lake-manifest.json")


def _summarize_results(
    checkpoints: list[dict[str, Any]],
    proposals: list[dict[str, Any]],
    results: list[dict[str, Any]],
    checkpoints_file: Path,
    proposals_file: Path,
    results_file: Path,
) -> dict[str, Any]:
    categories = Counter(result["analysis"]["category"] for result in results)
    areas = Counter(checkpoint["area"] for checkpoint in checkpoints)
    phases = Counter(checkpoint["phase"] for checkpoint in checkpoints)
    duplicates = sum(proposal["duplicate_within_checkpoint"] for proposal in proposals)
    model = proposals[0]["model"] if proposals else None
    return {
        "schema_version": PILOT_SCHEMA_VERSION,
        "pilot": "reprover_compatibility",
        "state": "complete",
        "purpose": "analysis_only_not_training_data",
        "selection": checkpoints[0].get("selection") if checkpoints else None,
        "model": model,
        "lean_environment": {
            "toolchain": (LEAN_PROJECT / "lean-toolchain")
            .read_text(encoding="utf-8")
            .strip(),
            "mathlib_revision": _mathlib_revision(),
        },
        "counts": {
            "checkpoints": len(checkpoints),
            "parents": len({checkpoint["parent_id"] for checkpoint in checkpoints}),
            "proposals": len(proposals),
            "duplicates_within_checkpoint": duplicates,
            "outcomes": dict(sorted(categories.items())),
            "areas": dict(sorted(areas.items())),
            "phases": dict(sorted(phases.items())),
        },
        "artifacts": {
            "checkpoints": {
                "file": str(checkpoints_file),
                "sha256": _sha256_file(checkpoints_file),
            },
            "proposals": {
                "file": str(proposals_file),
                "sha256": _sha256_file(proposals_file),
            },
            "results": {
                "file": str(results_file),
                "sha256": _sha256_file(results_file),
            },
        },
        "interpretation": {
            "automatic_compatibility_decision": False,
            "note": (
                "Outcome labels are derived for analysis only. Compatibility must be "
                "decided after inspecting both the distribution and exact examples."
            ),
        },
    }


def _truncate(value: str, limit: int = 1800) -> str:
    if len(value) <= limit:
        return value
    return value[:limit] + "\n… <report display truncated>"


def _render_report(summary: dict[str, Any], results: list[dict[str, Any]]) -> str:
    counts = summary["counts"]
    lines = [
        "# ReProver compatibility pilot",
        "",
        "This is an analysis-only test. None of these proposals or Lean responses are "
        "automatically added to the training dataset.",
        "",
        "## Setup",
        "",
        f"- Checkpoints: **{counts['checkpoints']:,}** from "
        f"**{counts['parents']:,}** training-set proofs.",
        f"- Proposals checked: **{counts['proposals']:,}**.",
        f"- Model: `{summary['model']['name']}`.",
        f"- Model revision: `{summary['model'].get('resolved_revision') or summary['model']['requested_revision']}`.",
        f"- Lean: `{summary['lean_environment']['toolchain']}`.",
        f"- Mathlib: `{summary['lean_environment']['mathlib_revision']}`.",
        "- Generation: deterministic beam search.",
        "",
        "## Outcomes",
        "",
        "| Outcome | Attempts | Share |",
        "|---|---:|---:|",
    ]
    for category, value in sorted(counts["outcomes"].items()):
        lines.append(
            f"| `{category}` | {value:,} | {value / counts['proposals']:.1%} |"
        )
    lines.extend(
        [
            f"| Duplicate suggestion within one checkpoint | "
            f"{counts['duplicates_within_checkpoint']:,} | "
            f"{counts['duplicates_within_checkpoint'] / counts['proposals']:.1%} |",
            "",
            "No automatic pass/fail threshold is applied. The intended decision is whether "
            "most outputs are recognizable current Lean and whether rejected tactics are "
            "varied rather than dominated by syntax or obsolete names.",
            "",
            "## Checkpoint balance",
            "",
            f"- Areas: {json.dumps(counts['areas'], sort_keys=True)}",
            f"- Proof positions: {json.dumps(counts['phases'], sort_keys=True)}",
            "",
            "## Exact examples",
        ]
    )
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for result in results:
        by_category[result["analysis"]["category"]].append(result)
    for category in sorted(by_category):
        lines.extend(["", f"### `{category}`", ""])
        for result in by_category[category][:3]:
            lines.extend(
                [
                    f"#### {result['declaration']['name']} — candidate {result['rank']}",
                    "",
                    f"Area: `{result['area']}`; proof position: `{result['phase']}`.",
                    "",
                    "Input proof state:",
                    "",
                    "```lean",
                    _truncate(result["model_input"]),
                    "```",
                    "",
                    "ReProver proposal:",
                    "",
                    "```lean",
                    _truncate(result["tactic"]),
                    "```",
                    "",
                ]
            )
            if result["system_error"]:
                lines.extend(["System error:", "", "```text", result["system_error"], "```"])
                continue
            output = result["lean_output"]
            rendered_goals = "\n\n".join(_render_goal(goal) for goal in output["goals"])
            rendered_diagnostics = "\n\n".join(
                f"[{diagnostic['severity']}] {diagnostic['message']}"
                for diagnostic in output["diagnostics"]
            )
            lines.extend(
                [
                    "Lean goals after the proposal:",
                    "",
                    "```text",
                    _truncate(rendered_goals or "<NO_GOALS>"),
                    "```",
                    "",
                    "Lean diagnostics:",
                    "",
                    "```text",
                    _truncate(rendered_diagnostics or "<NO_DIAGNOSTICS>"),
                    "```",
                ]
            )
    lines.append("")
    return "\n".join(lines)

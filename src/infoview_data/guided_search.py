"""Paired ordinary and transition-probe-guided ReProver proof search."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gc
import hashlib
import json
from pathlib import Path
import statistics
from typing import Any, Callable, Iterable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.original_transition import (
    _actual_by_proof,
    _parent_candidates,
)
from infoview_data.probe_activations import _HuggingFaceActivationRuntime
from infoview_data.reprover_pilot import (
    DEFAULT_REPROVER_MODEL,
    DEFAULT_REPROVER_REVISION,
    _clean_reprover_tactic,
    _default_lean_evaluation,
    _default_reprover_generation,
    _load_assignments,
    _read_jsonl,
    _short_id,
    _stable_hash,
    _write_jsonl,
)
from infoview_data.reprover_search import _goal_state_hash, _goal_state_text
from infoview_data.search_utils import (
    canonical_hash as _canonical_hash,
    continuation_separator as _continuation_separator,
    source_prefix_bytes as _source_prefix_bytes,
)
from infoview_data.shards import (
    DEFAULT_SHARD_OUTPUT,
    _atomic_write_json,
    _atomic_write_text,
    _module_parts,
    _sha256_file,
    load_corpus_manifest,
)
from infoview_data.split import DEFAULT_SPLIT_ASSIGNMENTS
from infoview_data.token_audit import format_prompt
from infoview_data.transition_outcome_probe import (
    DEFAULT_TRANSITION_PROBE_OUTPUT,
    OUTCOME_NAMES,
)
from infoview_data.transition_pilot import derive_transition_outcome


GUIDED_SEARCH_SCHEMA_VERSION = "1.1.0"
BASE_POLICIES = ("baseline", "guided")
PRUNING_POLICY = "guided_pruned"
BAD_PREDICTIONS = frozenset({"error", "unchanged"})
GUIDED_PRIORITY = {
    "closed": 0,
    "changed_open": 1,
    "unchanged": 2,
    "error": 3,
}
DEFAULT_ORIGINAL_CHECKPOINTS = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "reprover_original_transition_full"
    / "checkpoints.jsonl"
)
DEFAULT_CORPUS_MANIFEST = PROJECT_ROOT / "manifests" / "elementary_discrete_math.json"
DEFAULT_GUIDED_SEARCH_ROOT = (
    PROJECT_ROOT / "data" / "intermediate" / "guided_reprover_search"
)
DEFAULT_GUIDED_SEARCH_REPORT = (
    PROJECT_ROOT / "reports" / "guided_reprover_search_results.md"
)
DEFAULT_SFT_MODEL = PROJECT_ROOT / "artifacts" / "qwen_sft_full" / "final"
DEFAULT_GUIDED_SEARCH_SEED = "guided-reprover-search-v1"
DEFAULT_BUDGETS = (10, 25, 50, 100)

SearchGenerator = Callable[
    [list[str], int], tuple[list[list[str]], dict[str, Any]]
]
OutcomeScorer = Callable[[list[str]], list[str]]
SearchEvaluator = Callable[[list[dict[str, Any]], int], list[dict[str, Any]]]


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _part_directory(root: Path, part: int) -> Path:
    return root / "parts" / f"part-{part:02d}"


def _state_file(directory: Path) -> Path:
    return directory / "state.json"


def _theorems_file(directory: Path) -> Path:
    return directory / "theorems.jsonl"


def _round_generation_file(directory: Path, round_index: int) -> Path:
    return directory / "rounds" / f"round-{round_index:02d}-generation.json"


def _round_results_file(directory: Path, round_index: int) -> Path:
    return directory / "rounds" / f"round-{round_index:02d}-results.jsonl"


def _round_pruning_audits_file(directory: Path, round_index: int) -> Path:
    return directory / "rounds" / f"round-{round_index:02d}-pruning-audits.jsonl"


def _policy_names(config: dict[str, Any]) -> tuple[str, ...]:
    """Return configured policies while remaining compatible with v1 runs."""
    return tuple(config.get("policies", BASE_POLICIES))


def _find_start_checkpoints(
    parent_ids: set[str],
    manifest_file: Path,
    shard_root: Path,
    assignments_file: Path,
    *,
    max_state_characters: int = 4_000,
    max_state_utf8_bytes: int = 2_299,
) -> list[dict[str, Any]]:
    """Recover the genuine post-`by` checkpoint for each requested proof."""
    if not parent_ids:
        raise ValueError("No proof parents were requested")
    manifest = load_corpus_manifest(manifest_file)
    assignments = _load_assignments(assignments_file, ("train", "validation", "test"))
    missing_assignments = parent_ids - set(assignments)
    if missing_assignments:
        raise ValueError(
            f"Missing split assignments for {len(missing_assignments)} proofs"
        )
    by_module: dict[str, set[str]] = defaultdict(set)
    for parent_id in parent_ids:
        by_module[assignments[parent_id]["module"]].add(parent_id)

    root = shard_root.expanduser().resolve()
    starts: dict[str, dict[str, Any]] = {}
    entries = {entry.module: entry for entry in manifest.entries}
    missing_modules = set(by_module) - set(entries)
    if missing_modules:
        raise ValueError(f"Missing corpus modules: {sorted(missing_modules)[:3]}")
    for module, module_parents in sorted(by_module.items()):
        entry = entries[module]
        canonical_file = root.joinpath(*_module_parts(module), "canonical.jsonl")
        if not canonical_file.is_file():
            raise ValueError(f"Missing canonical shard for {module}")
        records_by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for record in _read_jsonl(canonical_file):
            parent_id = record["variant"]["parent_id"]
            if parent_id in module_parents:
                records_by_parent[parent_id].append(record)
        source_bytes = entry.path.read_bytes()
        source_sha256 = _sha256_file(entry.path)
        for parent_id in module_parents:
            records = records_by_parent.get(parent_id, [])
            if not records or not _actual_by_proof(records):
                continue
            candidates = _parent_candidates(
                records,
                assignments[parent_id],
                entry.path,
                entry.project_file,
                source_bytes,
                source_sha256,
                max_state_characters=max_state_characters,
                max_state_utf8_bytes=max_state_utf8_bytes,
            )
            post_by = [
                candidate
                for candidate in candidates
                if candidate["transition_boundary"]["after_by"]
            ]
            if post_by:
                starts[parent_id] = min(
                    post_by, key=lambda candidate: candidate["checkpoint_id"]
                )
    missing = parent_ids - set(starts)
    if missing:
        raise ValueError(
            f"Could not recover post-by checkpoints for {len(missing)} proofs"
        )
    return [starts[parent_id] for parent_id in sorted(starts)]


def _new_node(checkpoint: dict[str, Any]) -> dict[str, Any]:
    lean_output = checkpoint["original_lean_output"]
    state_hash = _goal_state_hash(lean_output)
    return {
        "node_id": _short_id("paired-search-node", checkpoint["checkpoint_id"], "root"),
        "depth": 0,
        "source_additions": [],
        "qwen_code": checkpoint["initial_code"],
        "current_state": checkpoint["model_input"],
        "lean_output": lean_output,
        "state_sha256": state_hash,
        "candidates": None,
        "next_candidate": 0,
    }


def _new_policy(checkpoint: dict[str, Any]) -> dict[str, Any]:
    root = _new_node(checkpoint)
    return {
        "status": "active",
        "terminal_reason": None,
        "lean_calls": 0,
        "solved_at_call": None,
        "seen_state_sha256": [root["state_sha256"]],
        "stack": [root],
        "trace": [],
    }


def initialize_paired_search_parts(
    checkpoints: list[dict[str, Any]],
    output_directory: Path,
    *,
    parts: int,
    candidates_per_state: int,
    lean_call_budget: int,
    max_rounds: int,
    budgets: tuple[int, ...] = DEFAULT_BUDGETS,
    seed: str = DEFAULT_GUIDED_SEARCH_SEED,
    include_pruning_policy: bool = False,
) -> dict[str, Any]:
    """Initialize independent paired-search shards from start checkpoints."""
    if not checkpoints:
        raise ValueError("At least one theorem checkpoint is required")
    if parts <= 0 or parts > len(checkpoints):
        raise ValueError("Part count must be between one and theorem count")
    if candidates_per_state <= 0 or lean_call_budget <= 0 or max_rounds <= 0:
        raise ValueError("Search limits must be positive")
    if not budgets or any(value <= 0 or value > lean_call_budget for value in budgets):
        raise ValueError("Reported budgets must be positive and within the run budget")
    parent_ids = [checkpoint["parent_id"] for checkpoint in checkpoints]
    if len(set(parent_ids)) != len(parent_ids):
        raise ValueError("Paired search requires one checkpoint per proof")
    splits = {checkpoint["split"] for checkpoint in checkpoints}
    if len(splits) != 1:
        raise ValueError("A paired search run must use exactly one data split")

    output_directory = output_directory.expanduser().resolve()
    if (output_directory / "preparation.json").exists():
        raise ValueError(f"Paired search already exists at {output_directory}")
    ordered = sorted(
        checkpoints,
        key=lambda checkpoint: (
            _stable_hash(seed, checkpoint["parent_id"]),
            checkpoint["parent_id"],
        ),
    )
    buckets = [[] for _ in range(parts)]
    for index, checkpoint in enumerate(ordered):
        buckets[index % parts].append(checkpoint)

    policies = BASE_POLICIES + ((PRUNING_POLICY,) if include_pruning_policy else ())
    config = {
        "policies": list(policies),
        "candidates_per_state": candidates_per_state,
        "lean_call_budget": lean_call_budget,
        "max_rounds": max_rounds,
        "reported_budgets": sorted(set(budgets)),
        "seed": seed,
        "split": next(iter(splits)),
        "reprover": {
            "model": DEFAULT_REPROVER_MODEL,
            "revision": DEFAULT_REPROVER_REVISION,
            "generation_method": "deterministic_beam_search",
            "batch_size": 4,
            "max_input_tokens": 2_300,
            "max_state_utf8_bytes": 2_299,
            "max_new_tokens": 128,
        },
        "classifier": {
            "model": str(DEFAULT_SFT_MODEL),
            "selection": "highest validation balanced accuracy only",
            "ordering": "closed, changed_open, unchanged, error; ReProver rank breaks ties",
            "discard_candidates": False,
            "unanimous_bad_pruning": include_pruning_policy,
        },
        "search": {
            "method": "depth_first_with_backtracking",
            "ordinary_policy": "ReProver rank",
            "guided_policy": "hard classifier outcome then ReProver rank",
            "guided_pruned_policy": (
                "guided ordering; prune a node when every candidate is predicted "
                "error or unchanged"
                if include_pruning_policy
                else None
            ),
        },
    }
    part_records = []
    for part, bucket in enumerate(buckets):
        directory = _part_directory(output_directory, part)
        (directory / "rounds").mkdir(parents=True, exist_ok=True)
        _write_jsonl(_theorems_file(directory), bucket)
        searches = []
        for checkpoint in bucket:
            searches.append(
                {
                    "search_id": _short_id(
                        "paired-guided-search", checkpoint["checkpoint_id"], seed
                    ),
                    "checkpoint_id": checkpoint["checkpoint_id"],
                    "parent_id": checkpoint["parent_id"],
                    "split": checkpoint["split"],
                    "area": checkpoint["area"],
                    "policies": {
                        policy: _new_policy(checkpoint) for policy in policies
                    },
                }
            )
        state = {
            "schema_version": GUIDED_SEARCH_SCHEMA_VERSION,
            "state": "needs_generation",
            "round": 0,
            "part": part,
            "config": config,
            "config_sha256": _canonical_hash(config),
            "generation_cache": {},
            "classifier_selection": None,
            "physical_lean_evaluations": 0,
            "audit_physical_lean_evaluations": 0,
            "pruning_audits": [],
            "searches": searches,
        }
        _atomic_write_json(_state_file(directory), state)
        part_records.append(
            {
                "part": part,
                "theorems": len(bucket),
                "directory": str(directory),
                "parents_sha256": _canonical_hash(
                    [checkpoint["parent_id"] for checkpoint in bucket]
                ),
            }
        )
    preparation = {
        "schema_version": GUIDED_SEARCH_SCHEMA_VERSION,
        "state": "ready",
        "theorems": len(checkpoints),
        "parts": parts,
        "split": next(iter(splits)),
        "config": config,
        "config_sha256": _canonical_hash(config),
        "partitions": part_records,
    }
    output_directory.mkdir(parents=True, exist_ok=True)
    _atomic_write_json(output_directory / "preparation.json", preparation)
    return preparation


def prepare_paired_search(
    original_checkpoints_file: Path,
    corpus_manifest_file: Path,
    shard_root: Path,
    assignments_file: Path,
    output_directory: Path,
    *,
    split: str,
    count: int | None,
    parts: int,
    candidates_per_state: int,
    lean_call_budget: int,
    max_rounds: int,
    budgets: tuple[int, ...] = DEFAULT_BUDGETS,
    seed: str = DEFAULT_GUIDED_SEARCH_SEED,
    include_pruning_policy: bool = False,
) -> dict[str, Any]:
    """Select proof-disjoint claims and initialize the paired search."""
    if split not in {"train", "validation", "test"}:
        raise ValueError(f"Unknown split: {split}")
    parents = sorted(
        {
            checkpoint["parent_id"]
            for checkpoint in _read_jsonl(original_checkpoints_file)
            if checkpoint.get("split") == split
        },
        key=lambda parent_id: (_stable_hash(seed, split, parent_id), parent_id),
    )
    if count is not None:
        if count <= 0 or count > len(parents):
            raise ValueError(
                f"Requested {count} {split} proofs but only {len(parents)} exist"
            )
        parents = parents[:count]
    checkpoints = _find_start_checkpoints(
        set(parents), corpus_manifest_file, shard_root, assignments_file
    )
    checkpoints.sort(
        key=lambda checkpoint: (_stable_hash(seed, checkpoint["parent_id"]), checkpoint["parent_id"])
    )
    return initialize_paired_search_parts(
        checkpoints,
        output_directory,
        parts=parts,
        candidates_per_state=candidates_per_state,
        lean_call_budget=lean_call_budget,
        max_rounds=max_rounds,
        budgets=budgets,
        seed=seed,
        include_pruning_policy=include_pruning_policy,
    )


def select_classifier_layer(
    probe_root: Path = DEFAULT_TRANSITION_PROBE_OUTPUT,
    *,
    model_key: str = "sft",
) -> dict[str, Any]:
    """Choose a representation using validation scores, never test scores."""
    probe_root = probe_root.expanduser().resolve()
    candidates = []
    layer = 0
    while True:
        result_file = probe_root / model_key / f"layer-{layer:02d}" / "results.json"
        if not result_file.is_file():
            break
        result = json.loads(result_file.read_text(encoding="utf-8"))
        selected_c = result["regularization_selection"]["selected_inverse_strength_C"]
        scores = result["regularization_selection"][
            "validation_balanced_accuracy_by_C"
        ]
        validation_score = scores[str(selected_c)]
        candidates.append(
            {
                "layer": layer,
                "representation_name": result["representation_name"],
                "validation_balanced_accuracy": validation_score,
                "selected_inverse_strength_C": selected_c,
                "weights": result["artifacts"]["weights"],
            }
        )
        layer += 1
    if not candidates:
        raise ValueError(f"No {model_key} transition probes found at {probe_root}")
    return max(
        candidates,
        key=lambda row: (row["validation_balanced_accuracy"], -row["layer"]),
    )


class TransitionOutcomeScorer:
    """Apply the validation-selected SFT linear probe to attempted code."""

    def __init__(
        self,
        model_name: str,
        probe_root: Path,
        *,
        device: str = "cuda",
        batch_size: int = 8,
    ):
        if batch_size <= 0:
            raise ValueError("Classifier batch size must be positive")
        import numpy as np

        self._np = np
        self.selection = select_classifier_layer(probe_root, model_key="sft")
        weights_path = (
            probe_root
            / "sft"
            / f"layer-{self.selection['layer']:02d}"
            / "probe.npz"
        )
        if not weights_path.is_file():
            raise ValueError(f"Missing selected probe weights: {weights_path}")
        with np.load(weights_path, allow_pickle=False) as weights:
            self._coefficients = weights["coefficients"].astype(np.float32)
            self._intercepts = weights["intercepts"].astype(np.float32)
            self._mean = weights["scaler_mean"].astype(np.float32)
            self._scale = weights["scaler_scale"].astype(np.float32)
        self._runtime = _HuggingFaceActivationRuntime(model_name, device)
        self._batch_size = batch_size
        if self.selection["layer"] >= self._runtime.metadata["representation_count"]:
            raise ValueError("Selected probe layer is outside the SFT model")

    def __call__(self, input_codes: list[str]) -> list[str]:
        if not input_codes:
            return []
        predictions = []
        layer = self.selection["layer"]
        for start in range(0, len(input_codes), self._batch_size):
            prompts = [
                format_prompt(code)
                for code in input_codes[start : start + self._batch_size]
            ]
            activations, _ = self._runtime.extract(prompts)
            values = activations[:, layer, :].astype(self._np.float32)
            scaled = (values - self._mean) / self._scale
            logits = scaled @ self._coefficients.T + self._intercepts
            predictions.extend(int(value) for value in logits.argmax(axis=1))
        return [OUTCOME_NAMES[index] for index in predictions]


def _generation_cache_key(parent_id: str, node: dict[str, Any]) -> str:
    return hashlib.sha256(
        f"{parent_id}\0{node['current_state']}".encode("utf-8")
    ).hexdigest()


def _normalize_policy_stack(
    policy_state: dict[str, Any], *, max_state_utf8_bytes: int
) -> None:
    """Backtrack over exhausted or unsupported nodes."""
    while policy_state["status"] == "active" and policy_state["stack"]:
        node = policy_state["stack"][-1]
        candidates = node.get("candidates")
        if candidates is not None and node["next_candidate"] >= len(candidates):
            policy_state["stack"].pop()
            continue
        if candidates is None and len(node["current_state"].encode("utf-8")) > max_state_utf8_bytes:
            policy_state["trace"].append(
                {
                    "event": "state_skipped",
                    "reason": "reprover_input_too_long",
                    "node_id": node["node_id"],
                    "depth": node["depth"],
                }
            )
            policy_state["stack"].pop()
            continue
        break
    if policy_state["status"] == "active" and not policy_state["stack"]:
        policy_state["status"] = "dead_end"
        policy_state["terminal_reason"] = "search_stack_exhausted"


def generate_paired_search_round(
    directory: Path,
    *,
    round_index: int,
    device: str = "cuda",
    generator: SearchGenerator | None = None,
    scorer: OutcomeScorer | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Generate shared candidates and attach policy-specific ordering."""
    directory = directory.expanduser().resolve()
    state_path = _state_file(directory)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if state["round"] > round_index:
        return json.loads(_round_generation_file(directory, round_index).read_text())
    if state["round"] != round_index or state["state"] != "needs_generation":
        raise ValueError(
            f"Part is at round {state['round']} in state {state['state']}, "
            f"not generation round {round_index}"
        )
    max_bytes = state["config"]["reprover"]["max_state_utf8_bytes"]
    theorems = {
        theorem["checkpoint_id"]: theorem
        for theorem in _read_jsonl(_theorems_file(directory))
    }
    waiting = []
    for search in state["searches"]:
        for policy_name in _policy_names(state["config"]):
            policy_state = search["policies"][policy_name]
            _normalize_policy_stack(
                policy_state, max_state_utf8_bytes=max_bytes
            )
            if policy_state["status"] != "active":
                continue
            node = policy_state["stack"][-1]
            if node["candidates"] is None:
                waiting.append((search, policy_name, policy_state, node))

    cache = state["generation_cache"]
    missing: dict[str, dict[str, Any]] = {}
    for search, _, _, node in waiting:
        key = _generation_cache_key(search["parent_id"], node)
        if key not in cache:
            missing.setdefault(key, node)
    missing_keys = list(missing)
    current_states = [missing[key]["current_state"] for key in missing_keys]
    candidate_count = state["config"]["candidates_per_state"]
    if current_states:
        if generator is not None:
            generated, model_metadata = generator(current_states, candidate_count)
        else:
            reprover = state["config"]["reprover"]
            generated, model_metadata = _default_reprover_generation(
                current_states,
                candidate_count,
                model_name=reprover["model"],
                revision=reprover["revision"],
                batch_size=reprover["batch_size"],
                device_name=device,
                max_input_tokens=reprover["max_input_tokens"],
                max_new_tokens=reprover["max_new_tokens"],
                generation_method="beam",
                temperature=1.0,
                top_p=0.95,
                seed=0,
                progress=progress,
            )
        if len(generated) != len(missing_keys):
            raise ValueError("ReProver returned the wrong number of candidate pools")
        for key, raw_tactics in zip(missing_keys, generated, strict=True):
            seen = set()
            tactics = []
            for rank, raw_tactic in enumerate(raw_tactics, start=1):
                tactic = _clean_reprover_tactic(raw_tactic)
                if not tactic or tactic in seen:
                    continue
                seen.add(tactic)
                tactics.append(
                    {"rank": rank, "raw_tactic": raw_tactic, "tactic": tactic}
                )
            cache[key] = tactics
        state.setdefault("reprover_model", model_metadata)

    # ReProver and the 3B SFT model are loaded sequentially in production.
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass

    guided_candidates: list[
        tuple[
            dict[str, Any],
            str,
            dict[str, Any],
            dict[str, Any],
            list[dict[str, Any]],
        ]
    ] = []
    for search, policy_name, _, node in waiting:
        key = _generation_cache_key(search["parent_id"], node)
        separator = _continuation_separator(
            theorems[search["checkpoint_id"]], node["depth"]
        )
        candidates = [
            {
                **candidate,
                "separator": separator,
                "input_code": node["qwen_code"] + separator + candidate["tactic"],
                "predicted_label": None,
            }
            for candidate in cache[key]
        ]
        if policy_name in {"guided", PRUNING_POLICY}:
            guided_candidates.append(
                (search, policy_name, policy_state, node, candidates)
            )
        else:
            node["candidates"] = candidates
            node["next_candidate"] = 0

    score_inputs = list(
        dict.fromkeys(
            candidate["input_code"]
            for _, _, _, _, candidates in guided_candidates
            for candidate in candidates
        )
    )
    if score_inputs:
        if scorer is None:
            scorer_object = TransitionOutcomeScorer(
                str(DEFAULT_SFT_MODEL), DEFAULT_TRANSITION_PROBE_OUTPUT, device=device
            )
            predictions = scorer_object(score_inputs)
            selection = scorer_object.selection
        else:
            predictions = scorer(score_inputs)
            selection = getattr(scorer, "selection", {"source": "injected"})
        if len(predictions) != len(score_inputs):
            raise ValueError("Outcome scorer returned the wrong prediction count")
        prediction_by_input = dict(zip(score_inputs, predictions, strict=True))
        for search, policy_name, policy_state, node, candidates in guided_candidates:
            for candidate in candidates:
                prediction = prediction_by_input[candidate["input_code"]]
                if prediction not in GUIDED_PRIORITY:
                    raise ValueError(f"Unknown classifier prediction: {prediction}")
                candidate["predicted_label"] = prediction
            candidates.sort(
                key=lambda candidate: (
                    GUIDED_PRIORITY[candidate["predicted_label"]],
                    candidate["rank"],
                )
            )
            should_prune = (
                policy_name == PRUNING_POLICY
                and bool(candidates)
                and all(
                    candidate["predicted_label"] in BAD_PREDICTIONS
                    for candidate in candidates
                )
            )
            if should_prune:
                audit_id = _short_id(
                    "guided-pruning-audit",
                    search["search_id"],
                    node["node_id"],
                    round_index,
                )
                audit = {
                    "audit_id": audit_id,
                    "status": "pending",
                    "round": round_index,
                    "search_id": search["search_id"],
                    "checkpoint_id": search["checkpoint_id"],
                    "parent_id": search["parent_id"],
                    "node_id": node["node_id"],
                    "depth": node["depth"],
                    "source_additions": node["source_additions"],
                    "before_lean_output": node["lean_output"],
                    "candidates": candidates,
                }
                state.setdefault("pruning_audits", []).append(audit)
                policy_state["trace"].append(
                    {
                        "event": "classifier_pruned_node",
                        "round": round_index,
                        "audit_id": audit_id,
                        "node_id": node["node_id"],
                        "depth": node["depth"],
                        "candidate_count": len(candidates),
                        "predicted_labels": dict(
                            sorted(
                                Counter(
                                    candidate["predicted_label"]
                                    for candidate in candidates
                                ).items()
                            )
                        ),
                    }
                )
                node["candidates"] = []
            else:
                node["candidates"] = candidates
            node["next_candidate"] = 0
        if state["classifier_selection"] is None:
            state["classifier_selection"] = selection
        elif state["classifier_selection"] != selection:
            raise ValueError("Classifier selection changed during the search")
    elif guided_candidates:
        # An entirely empty/duplicate-only ReProver pool is still a completed
        # generation. Mark it as exhausted so evaluation can backtrack instead
        # of requesting the same empty pool forever.
        for _, _, _, node, candidates in guided_candidates:
            node["candidates"] = candidates
            node["next_candidate"] = 0

    state["state"] = "ready_for_evaluation"
    _atomic_write_json(state_path, state)
    artifact = {
        "schema_version": GUIDED_SEARCH_SCHEMA_VERSION,
        "round": round_index,
        "part": state["part"],
        "policy_nodes_waiting": len(waiting),
        "unique_reprover_generations": len(missing_keys),
        "cache_entries": len(cache),
        "guided_candidates_scored": len(score_inputs),
        "classifier_selection": state["classifier_selection"],
    }
    _atomic_write_json(_round_generation_file(directory, round_index), artifact)
    return artifact


def _next_attempts(
    state: dict[str, Any], theorems: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    selected = []
    budget = state["config"]["lean_call_budget"]
    max_bytes = state["config"]["reprover"]["max_state_utf8_bytes"]
    for search in state["searches"]:
        checkpoint = theorems[search["checkpoint_id"]]
        for policy_name in _policy_names(state["config"]):
            policy_state = search["policies"][policy_name]
            if policy_state["status"] != "active":
                continue
            if policy_state["lean_calls"] >= budget:
                policy_state["status"] = "budget_exhausted"
                policy_state["terminal_reason"] = "lean_call_budget_reached"
                continue
            _normalize_policy_stack(
                policy_state, max_state_utf8_bytes=max_bytes
            )
            if policy_state["status"] != "active":
                continue
            node = policy_state["stack"][-1]
            if node["candidates"] is None:
                continue
            candidate = node["candidates"][node["next_candidate"]]
            node["next_candidate"] += 1
            source = (
                _source_prefix_bytes(checkpoint)
                + "".join(node["source_additions"]).encode("utf-8")
                + (candidate["separator"] + candidate["tactic"]).encode("utf-8")
            )
            selected.append(
                {
                    "attempt_id": _short_id(
                        "paired-search-attempt",
                        search["search_id"],
                        policy_name,
                        policy_state["lean_calls"] + 1,
                        node["node_id"],
                        candidate["rank"],
                    ),
                    "search": search,
                    "policy_name": policy_name,
                    "policy_state": policy_state,
                    "node": node,
                    "candidate": candidate,
                    "_source_bytes": source,
                    "_declaration_start": checkpoint["source"][
                        "declaration_start_byte"
                    ],
                    "_source_file": checkpoint["source"]["file"],
                }
            )
    return selected


def _evaluate_uncached_sources(
    attempts: list[dict[str, Any]],
    response_cache: dict[str, dict[str, Any]],
    evaluate: SearchEvaluator,
    batch_size: int,
) -> tuple[dict[str, str], int]:
    """Evaluate each new source once and retain responses for this round."""
    attempt_hashes: dict[str, str] = {}
    missing_by_hash: dict[str, dict[str, Any]] = {}
    for attempt in attempts:
        source_hash = hashlib.sha256(attempt["_source_bytes"]).hexdigest()
        attempt_hashes[attempt["_attempt_key"]] = source_hash
        if source_hash not in response_cache:
            missing_by_hash.setdefault(
                source_hash,
                {
                    "proposal_id": source_hash[:20],
                    "tactic": attempt["candidate"]["tactic"],
                    "_source_bytes": attempt["_source_bytes"],
                    "_declaration_start": attempt["_declaration_start"],
                    "_source_file": attempt["_source_file"],
                },
            )
    missing = list(missing_by_hash.values())
    if missing:
        responses = evaluate(missing, batch_size)
        if len(responses) != len(missing):
            raise ValueError("Lean evaluator returned the wrong response count")
        for source_hash, response in zip(
            missing_by_hash, responses, strict=True
        ):
            if response.get("system_error") is not None:
                raise RuntimeError(f"Lean system error: {response['system_error']}")
            response_cache[source_hash] = response
    return attempt_hashes, len(missing)


def _audit_pending_pruning_decisions(
    state: dict[str, Any],
    theorems: dict[str, dict[str, Any]],
    evaluate: SearchEvaluator,
    response_cache: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """Verify pruned candidates without charging the simulated policy."""
    pending = [
        audit
        for audit in state.get("pruning_audits", [])
        if audit["status"] == "pending"
    ]
    attempts = []
    for audit in pending:
        checkpoint = theorems[audit["checkpoint_id"]]
        prefix = _source_prefix_bytes(checkpoint)
        additions = "".join(audit["source_additions"]).encode("utf-8")
        for candidate_index, candidate in enumerate(audit["candidates"]):
            attempts.append(
                {
                    "_attempt_key": f"{audit['audit_id']}:{candidate_index}",
                    "audit": audit,
                    "candidate": candidate,
                    "_source_bytes": prefix
                    + additions
                    + (candidate["separator"] + candidate["tactic"]).encode(
                        "utf-8"
                    ),
                    "_declaration_start": checkpoint["source"][
                        "declaration_start_byte"
                    ],
                    "_source_file": checkpoint["source"]["file"],
                }
            )
    if not attempts:
        return [], 0
    attempt_hashes, physical_calls = _evaluate_uncached_sources(
        attempts,
        response_cache,
        evaluate,
        state["config"].get("lean_batch_size", 50),
    )
    attempts_by_audit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for attempt in attempts:
        attempts_by_audit[attempt["audit"]["audit_id"]].append(attempt)
    completed = []
    searches_by_id = {
        search["search_id"]: search for search in state["searches"]
    }
    for audit in pending:
        candidate_results = []
        for attempt in attempts_by_audit[audit["audit_id"]]:
            source_hash = attempt_hashes[attempt["_attempt_key"]]
            after = response_cache[source_hash].get("lean_output")
            outcome = derive_transition_outcome(
                attempt["candidate"]["tactic"],
                audit["before_lean_output"],
                after,
                None,
            )
            candidate_results.append(
                {
                    "rank": attempt["candidate"]["rank"],
                    "tactic": attempt["candidate"]["tactic"],
                    "predicted_label": attempt["candidate"]["predicted_label"],
                    "actual_label": outcome["outcome_label"],
                    "attempted_source_sha256": source_hash,
                }
            )
        actual_labels = [row["actual_label"] for row in candidate_results]
        audit["status"] = "complete"
        audit["candidate_results"] = candidate_results
        audit["actual_labels"] = dict(sorted(Counter(actual_labels).items()))
        audit["safe_to_prune"] = not any(
            label in {"changed_open", "closed"} for label in actual_labels
        )
        search = searches_by_id[audit["search_id"]]
        search["policies"][PRUNING_POLICY]["trace"].append(
            {
                "event": "classifier_pruning_audit",
                "round": audit["round"],
                "audit_id": audit["audit_id"],
                "node_id": audit["node_id"],
                "depth": audit["depth"],
                "safe_to_prune": audit["safe_to_prune"],
                "actual_labels": audit["actual_labels"],
            }
        )
        completed.append(audit)
    return completed, physical_calls


def evaluate_paired_search_round(
    directory: Path,
    *,
    round_index: int,
    evaluator: SearchEvaluator | None = None,
    progress: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    """Spend Lean calls sequentially until every policy needs new candidates."""
    directory = directory.expanduser().resolve()
    state_path = _state_file(directory)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    results_file = _round_results_file(directory, round_index)
    if state["round"] > round_index:
        return list(_jsonl(results_file))
    if state["round"] != round_index or state["state"] != "ready_for_evaluation":
        raise ValueError(
            f"Part is at round {state['round']} in state {state['state']}, "
            f"not evaluation round {round_index}"
        )
    theorems = {
        theorem["checkpoint_id"]: theorem
        for theorem in _read_jsonl(_theorems_file(directory))
    }
    evaluate = evaluator or _default_lean_evaluation
    all_results = []
    physical_calls = 0
    response_cache: dict[str, dict[str, Any]] = {}
    completed_audits, audit_physical_calls = _audit_pending_pruning_decisions(
        state, theorems, evaluate, response_cache
    )
    audit_response_hashes = set(response_cache)
    physical_calls += audit_physical_calls
    state["audit_physical_lean_evaluations"] = (
        state.get("audit_physical_lean_evaluations", 0) + audit_physical_calls
    )
    while True:
        attempts = _next_attempts(state, theorems)
        if not attempts:
            break
        for attempt in attempts:
            attempt["_attempt_key"] = attempt["attempt_id"]
        attempt_hashes, new_physical_calls = _evaluate_uncached_sources(
            attempts,
            response_cache,
            evaluate,
            state["config"].get("lean_batch_size", 50),
        )
        physical_calls += new_physical_calls
        for attempt in attempts:
            response = response_cache[attempt_hashes[attempt["attempt_id"]]]
            after = response.get("lean_output")
            node = attempt["node"]
            candidate = attempt["candidate"]
            outcome = derive_transition_outcome(
                candidate["tactic"], node["lean_output"], after, None
            )
            label = outcome["outcome_label"]
            policy_state = attempt["policy_state"]
            policy_state["lean_calls"] += 1
            trace = {
                "event": "lean_call",
                "call": policy_state["lean_calls"],
                "round": round_index,
                "policy": attempt["policy_name"],
                "search_id": attempt["search"]["search_id"],
                "parent_id": attempt["search"]["parent_id"],
                "node_id": node["node_id"],
                "depth": node["depth"],
                "reprover_rank": candidate["rank"],
                "tactic": candidate["tactic"],
                "predicted_label": candidate.get("predicted_label"),
                "outcome_label": label,
                "attempted_source_sha256": attempt_hashes[attempt["attempt_id"]],
            }
            policy_state["trace"].append(trace)
            all_results.append(trace)
            if label == "closed":
                policy_state["status"] = "solved"
                policy_state["terminal_reason"] = "proof_closed"
                policy_state["solved_at_call"] = policy_state["lean_calls"]
                policy_state["stack"] = []
                continue
            if label != "changed_open":
                continue
            if after is None:
                raise ValueError("Changed/open transition has no Lean output")
            state_hash = _goal_state_hash(after)
            if state_hash in policy_state["seen_state_sha256"]:
                trace["successor"] = "repeated_state_not_added"
                continue
            policy_state["seen_state_sha256"].append(state_hash)
            child = {
                "node_id": _short_id(
                    "paired-search-node", attempt["attempt_id"], state_hash
                ),
                "depth": node["depth"] + 1,
                "source_additions": node["source_additions"]
                + [candidate["separator"] + candidate["tactic"]],
                "qwen_code": candidate["input_code"],
                "current_state": _goal_state_text(after),
                "lean_output": after,
                "state_sha256": state_hash,
                "candidates": None,
                "next_candidate": 0,
            }
            policy_state["stack"].append(child)
            trace["successor"] = child["node_id"]
        # Preserve audit responses so later simulated policies can reuse those
        # physical checks. Ordinary policy responses retain the v1 behavior:
        # they are shared only when policies request them simultaneously.
        response_cache = {
            source_hash: response_cache[source_hash]
            for source_hash in audit_response_hashes
        }
    state["physical_lean_evaluations"] += physical_calls
    state["round"] += 1
    state["state"] = "needs_generation"
    _write_jsonl(results_file, all_results)
    _write_jsonl(
        _round_pruning_audits_file(directory, round_index), completed_audits
    )
    _atomic_write_json(state_path, state)
    if progress is not None:
        statuses = Counter(
            policy_state["status"]
            for search in state["searches"]
            for policy_state in search["policies"].values()
        )
        progress(
            f"Part {state['part']} round {round_index}: "
            f"{dict(sorted(statuses.items()))}; "
            f"logical calls={len(all_results)}, physical calls={physical_calls}"
        )
    return all_results


def _solved_within(policy_state: dict[str, Any], budget: int) -> bool:
    solved_at = policy_state.get("solved_at_call")
    return isinstance(solved_at, int) and solved_at <= budget


def _paired_policy_comparison(
    searches: list[dict[str, Any]], other_policy: str
) -> dict[str, Any]:
    paired = Counter()
    call_differences = []
    for search in searches:
        baseline = search["policies"]["baseline"]
        other = search["policies"][other_policy]
        baseline_solved = baseline["status"] == "solved"
        other_solved = other["status"] == "solved"
        if baseline_solved and other_solved:
            paired["both_solved"] += 1
            call_differences.append(
                baseline["solved_at_call"] - other["solved_at_call"]
            )
        elif baseline_solved:
            paired["baseline_only"] += 1
        elif other_solved:
            paired["other_only"] += 1
        else:
            paired["neither_solved"] += 1
    return {
        "outcomes": dict(sorted(paired.items())),
        "calls_saved_on_jointly_solved": {
            "count": len(call_differences),
            "mean_baseline_minus_other": (
                round(statistics.mean(call_differences), 6)
                if call_differences
                else None
            ),
            "median_baseline_minus_other": (
                round(statistics.median(call_differences), 6)
                if call_differences
                else None
            ),
        },
    }


def _summarize_pruning_audits(audits: list[dict[str, Any]]) -> dict[str, Any]:
    complete = [audit for audit in audits if audit.get("status") == "complete"]
    incomplete = len(audits) - len(complete)
    actual_labels = Counter()
    predicted_labels = Counter()
    for audit in complete:
        for result in audit["candidate_results"]:
            predicted_labels[result["predicted_label"]] += 1
            actual_labels[result["actual_label"]] += 1
    safe = sum(bool(audit["safe_to_prune"]) for audit in complete)
    unsafe = len(complete) - safe
    return {
        "nodes_pruned": len(audits),
        "completed_audits": len(complete),
        "incomplete_audits": incomplete,
        "safe_prunes": safe,
        "unsafe_prunes": unsafe,
        "safe_prune_rate": round(safe / len(complete), 6) if complete else None,
        "theorems_with_pruning": len({audit["parent_id"] for audit in audits}),
        "candidate_predictions": dict(sorted(predicted_labels.items())),
        "candidate_actual_outcomes": dict(sorted(actual_labels.items())),
    }


def _summarize_searches(
    searches: list[dict[str, Any]],
    config: dict[str, Any],
    pruning_audits: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    policies = _policy_names(config)
    budgets = config["reported_budgets"]
    curves = []
    for budget in budgets:
        solved = {
            policy: sum(
                _solved_within(search["policies"][policy], budget)
                for search in searches
            )
            for policy in policies
        }
        if PRUNING_POLICY in policies:
            row = {"lean_call_budget": budget, **solved}
            row["guided_minus_baseline"] = (
                solved["guided"] - solved["baseline"]
            )
            row["guided_pruned_minus_baseline"] = (
                solved[PRUNING_POLICY] - solved["baseline"]
            )
            row["guided_pruned_minus_guided"] = (
                solved[PRUNING_POLICY] - solved["guided"]
            )
        else:
            row = {
                "lean_call_budget": budget,
                "baseline_solved": solved["baseline"],
                "guided_solved": solved["guided"],
                "difference": solved["guided"] - solved["baseline"],
            }
        curves.append(row)
    policy_summaries = {}
    for policy_name in policies:
        states = [search["policies"][policy_name] for search in searches]
        solved_calls = [
            state["solved_at_call"]
            for state in states
            if state["solved_at_call"] is not None
        ]
        policy_summaries[policy_name] = {
            "solved": len(solved_calls),
            "solve_rate": round(len(solved_calls) / len(searches), 6),
            "total_logical_lean_calls": sum(state["lean_calls"] for state in states),
            "mean_calls_for_solved": (
                round(statistics.mean(solved_calls), 6) if solved_calls else None
            ),
            "median_calls_for_solved": (
                round(statistics.median(solved_calls), 6) if solved_calls else None
            ),
            "statuses": dict(sorted(Counter(state["status"] for state in states).items())),
        }
    comparisons = {
        policy: _paired_policy_comparison(searches, policy)
        for policy in policies
        if policy != "baseline"
    }
    result = {
        "theorems": len(searches),
        "budget_curve": curves,
        "policies": policy_summaries,
        "paired_comparisons": comparisons,
    }
    # Preserve the original two-policy summary surface.
    guided_comparison = comparisons["guided"]
    result["paired_outcomes"] = {
        **guided_comparison["outcomes"],
        "guided_only": guided_comparison["outcomes"].get("other_only", 0),
    }
    result["paired_outcomes"].pop("other_only", None)
    guided_savings = guided_comparison["calls_saved_on_jointly_solved"]
    result["calls_saved_on_jointly_solved"] = {
        "count": guided_savings["count"],
        "mean_baseline_minus_guided": guided_savings[
            "mean_baseline_minus_other"
        ],
        "median_baseline_minus_guided": guided_savings[
            "median_baseline_minus_other"
        ],
    }
    if PRUNING_POLICY in policies:
        result["pruning_audit"] = _summarize_pruning_audits(
            pruning_audits or []
        )
    return result


def finalize_paired_search_part(directory: Path) -> dict[str, Any]:
    """Close one part after all configured search rounds."""
    directory = directory.expanduser().resolve()
    state = json.loads(_state_file(directory).read_text(encoding="utf-8"))
    if state["round"] < state["config"]["max_rounds"]:
        raise ValueError("Paired search part has not completed all configured rounds")
    for search in state["searches"]:
        for policy_state in search["policies"].values():
            if policy_state["status"] == "active":
                policy_state["status"] = "round_limit"
                policy_state["terminal_reason"] = "maximum_generation_rounds_reached"
    state["state"] = "complete"
    _atomic_write_json(_state_file(directory), state)
    _write_jsonl(directory / "searches.jsonl", state["searches"])
    _write_jsonl(
        directory / "pruning_audits.jsonl", state.get("pruning_audits", [])
    )
    summary = {
        "schema_version": GUIDED_SEARCH_SCHEMA_VERSION,
        "state": "complete",
        "part": state["part"],
        "config": state["config"],
        "config_sha256": state["config_sha256"],
        "classifier_selection": state["classifier_selection"],
        "physical_lean_evaluations": state["physical_lean_evaluations"],
        "audit_physical_lean_evaluations": state.get(
            "audit_physical_lean_evaluations", 0
        ),
        **_summarize_searches(
            state["searches"],
            state["config"],
            state.get("pruning_audits", []),
        ),
    }
    _atomic_write_json(directory / "summary.json", summary)
    return summary


def _render_report(summary: dict[str, Any]) -> str:
    pruning_enabled = PRUNING_POLICY in summary["policies"]
    lines = [
        "# Classifier-guided ReProver search",
        "",
        "All searches start from the same theorem statements, use the same "
        "ReProver model and five-candidate setting, and receive the same maximum "
        "number of logical Lean calls. The guided condition changes tactic "
        "order.",
        "",
        f"- Theorems: {summary['theorems']:,}",
        f"- Split: `{summary['config']['split']}`",
        f"- Candidates per state: {summary['config']['candidates_per_state']}",
        f"- Maximum Lean calls per theorem: {summary['config']['lean_call_budget']}",
        f"- Validation-selected classifier representation: "
        f"`{(summary.get('classifier_selection') or {}).get('representation_name', 'none')}`",
        f"- Physical Lean evaluations performed: "
        f"{summary['physical_lean_evaluations']:,}",
    ]
    if pruning_enabled:
        lines.extend(
            [
                "- Pruning rule: backtrack without a logical Lean call when all "
                "five candidates are predicted as `error` or `unchanged`",
                "- Audit-only physical evaluations: "
                f"{summary.get('audit_physical_lean_evaluations', 0):,}",
                "",
                "| Lean-call limit | Ordinary solved | Reorder-only solved | "
                "Reorder + prune solved | Prune - ordinary |",
                "|---:|---:|---:|---:|---:|",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "| Lean-call limit | Ordinary solved | Guided solved | Difference |",
                "|---:|---:|---:|---:|",
            ]
        )
    for row in summary["budget_curve"]:
        if pruning_enabled:
            lines.append(
                f"| {row['lean_call_budget']} | {row['baseline']} | "
                f"{row['guided']} | {row[PRUNING_POLICY]} | "
                f"{row['guided_pruned_minus_baseline']:+d} |"
            )
        else:
            lines.append(
                f"| {row['lean_call_budget']} | {row['baseline_solved']} | "
                f"{row['guided_solved']} | {row['difference']:+d} |"
            )
    lines.extend(["", "## Maximum-budget results", ""])
    titles = {
        "baseline": "Ordinary",
        "guided": "Reorder-only",
        PRUNING_POLICY: "Reorder + prune",
    }
    for policy_name in _policy_names(summary["config"]):
        values = summary["policies"][policy_name]
        lines.append(
            f"- {titles[policy_name]}: "
            f"{values['solved']:,}/{summary['theorems']:,} solved "
            f"({values['solve_rate']:.1%}); "
            f"{values['total_logical_lean_calls']:,} logical Lean calls"
        )
    lines.extend(["", "## Paired theorem outcomes", ""])
    for policy_name, comparison in summary["paired_comparisons"].items():
        paired = comparison["outcomes"]
        savings = comparison["calls_saved_on_jointly_solved"]
        lines.extend(
            [
                f"### Ordinary vs. {titles[policy_name]}",
                "",
                f"- Both solved: {paired.get('both_solved', 0):,}",
                f"- Ordinary only: {paired.get('baseline_only', 0):,}",
                f"- {titles[policy_name]} only: "
                f"{paired.get('other_only', 0):,}",
                f"- Neither solved: {paired.get('neither_solved', 0):,}",
                f"- Median Lean calls saved on jointly solved theorems: "
                f"{savings['median_baseline_minus_other']}",
                "",
            ]
        )
    if pruning_enabled:
        audit = summary["pruning_audit"]
        safe_rate = audit["safe_prune_rate"]
        lines.extend(
            [
                "## Unanimous-bad pruning audit",
                "",
                f"- Nodes pruned: {audit['nodes_pruned']:,}",
                f"- Theorems with at least one pruned node: "
                f"{audit['theorems_with_pruning']:,}",
                f"- Safe prunes (no candidate actually changed or closed the "
                f"state): {audit['safe_prunes']:,}",
                f"- Unsafe prunes: {audit['unsafe_prunes']:,}",
                f"- Safe-prune rate: "
                f"{safe_rate:.1%}" if safe_rate is not None else "- Safe-prune rate: n/a",
                "- Actual candidate outcomes: "
                f"{audit['candidate_actual_outcomes']}",
                "",
                "Audit-only Lean checks reveal whether pruning decisions were "
                "correct but are not charged to the simulated pruning policy.",
                "",
            ]
        )
    lines.extend(
        [
            "The primary cost is logical Lean calls. Physical duplicate and "
            "audit checks may be executed once for computational efficiency, "
            "while each simulated policy is charged independently.",
        ]
    )
    return "\n".join(lines) + "\n"


def merge_paired_search_parts(
    root: Path,
    *,
    report_file: Path = DEFAULT_GUIDED_SEARCH_REPORT,
) -> dict[str, Any]:
    """Merge all complete part summaries and theorem-level traces."""
    root = root.expanduser().resolve()
    preparation = json.loads((root / "preparation.json").read_text(encoding="utf-8"))
    parts = preparation["parts"]
    summaries = []
    searches = []
    pruning_audits = []
    for part in range(parts):
        directory = _part_directory(root, part)
        summary_file = directory / "summary.json"
        if not summary_file.is_file():
            raise ValueError(f"Missing paired-search part summary: {summary_file}")
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
        if summary.get("state") != "complete":
            raise ValueError(f"Incomplete paired-search part: {part}")
        if summary["config_sha256"] != preparation["config_sha256"]:
            raise ValueError("Paired-search part configuration differs")
        summaries.append(summary)
        searches.extend(_jsonl(directory / "searches.jsonl"))
        audit_file = directory / "pruning_audits.jsonl"
        if audit_file.is_file():
            pruning_audits.extend(_jsonl(audit_file))
    parent_ids = [search["parent_id"] for search in searches]
    if len(set(parent_ids)) != len(parent_ids):
        raise ValueError("Paired-search parts contain duplicate theorems")
    if len(searches) != preparation["theorems"]:
        raise ValueError("Paired-search theorem coverage is incomplete")
    config = preparation["config"]
    combined = {
        "schema_version": GUIDED_SEARCH_SCHEMA_VERSION,
        "state": "complete",
        "experiment": "ordinary_vs_classifier_guided_reprover_search",
        "config": config,
        "config_sha256": preparation["config_sha256"],
        "classifier_selection": summaries[0]["classifier_selection"],
        "parts": parts,
        "physical_lean_evaluations": sum(
            summary["physical_lean_evaluations"] for summary in summaries
        ),
        "audit_physical_lean_evaluations": sum(
            summary.get("audit_physical_lean_evaluations", 0)
            for summary in summaries
        ),
        **_summarize_searches(searches, config, pruning_audits),
    }
    if any(
        summary["classifier_selection"] != combined["classifier_selection"]
        for summary in summaries
    ):
        raise ValueError("Paired-search classifier selection differs by part")
    _write_jsonl(root / "searches.jsonl", searches)
    _write_jsonl(root / "pruning_audits.jsonl", pruning_audits)
    _atomic_write_json(root / "summary.json", combined)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(combined))
    return combined


def paired_search_status(root: Path) -> dict[str, Any]:
    root = root.expanduser().resolve()
    preparation = json.loads((root / "preparation.json").read_text(encoding="utf-8"))
    rows = []
    for part in range(preparation["parts"]):
        state = json.loads(_state_file(_part_directory(root, part)).read_text())
        statuses = Counter(
            policy_state["status"]
            for search in state["searches"]
            for policy_state in search["policies"].values()
        )
        rows.append(
            {
                "part": part,
                "round": state["round"],
                "state": state["state"],
                "statuses": dict(sorted(statuses.items())),
            }
        )
    return {"parts": rows}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage", choices=("prepare", "generate", "evaluate", "finalize", "merge", "status")
    )
    parser.add_argument("--directory", type=Path, default=DEFAULT_GUIDED_SEARCH_ROOT)
    parser.add_argument("--part", type=int)
    parser.add_argument("--round", type=int)
    parser.add_argument("--split", choices=("train", "validation", "test"), default="validation")
    parser.add_argument("--count", type=int)
    parser.add_argument("--parts", type=int, default=4)
    parser.add_argument("--candidates", type=int, default=5)
    parser.add_argument("--lean-call-budget", type=int, default=25)
    parser.add_argument("--max-rounds", type=int, default=12)
    parser.add_argument("--budgets", nargs="+", type=int, default=(5, 10, 25))
    parser.add_argument("--include-pruning-policy", action="store_true")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--report", type=Path, default=DEFAULT_GUIDED_SEARCH_REPORT)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = _parser().parse_args(argv)
    if args.stage == "prepare":
        summary = prepare_paired_search(
            DEFAULT_ORIGINAL_CHECKPOINTS,
            DEFAULT_CORPUS_MANIFEST,
            DEFAULT_SHARD_OUTPUT,
            DEFAULT_SPLIT_ASSIGNMENTS,
            args.directory,
            split=args.split,
            count=args.count,
            parts=args.parts,
            candidates_per_state=args.candidates,
            lean_call_budget=args.lean_call_budget,
            max_rounds=args.max_rounds,
            budgets=tuple(args.budgets),
            include_pruning_policy=args.include_pruning_policy,
        )
        print(
            f"Paired search prepared: {summary['theorems']} {summary['split']} "
            f"theorems across {summary['parts']} parts"
        )
    elif args.stage == "generate":
        if args.part is None or args.round is None:
            raise SystemExit("--part and --round are required")
        result = generate_paired_search_round(
            _part_directory(args.directory, args.part),
            round_index=args.round,
            device=args.device,
            progress=lambda message: print(message, flush=True),
        )
        print(json.dumps(result, sort_keys=True))
    elif args.stage == "evaluate":
        if args.part is None or args.round is None:
            raise SystemExit("--part and --round are required")
        results = evaluate_paired_search_round(
            _part_directory(args.directory, args.part),
            round_index=args.round,
            progress=lambda message: print(message, flush=True),
        )
        print(json.dumps({"logical_results": len(results)}, sort_keys=True))
    elif args.stage == "finalize":
        if args.part is None:
            raise SystemExit("--part is required")
        summary = finalize_paired_search_part(
            _part_directory(args.directory, args.part)
        )
        print(json.dumps(summary["policies"], sort_keys=True))
    elif args.stage == "merge":
        summary = merge_paired_search_parts(args.directory, report_file=args.report)
        print(json.dumps(summary["policies"], sort_keys=True))
        print(f"Readable report: {args.report}")
    else:
        print(json.dumps(paired_search_status(args.directory), sort_keys=True))


if __name__ == "__main__":
    main()

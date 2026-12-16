"""ReProver-guided proof-search trajectories for transition-outcome probing."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from typing import Any, Callable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.reprover_pilot import (
    DEFAULT_REPROVER_MODEL,
    DEFAULT_REPROVER_REVISION,
    _balanced_checkpoint_sample,
    _clean_reprover_tactic,
    _default_lean_evaluation,
    _default_reprover_generation,
    _read_jsonl,
    _render_goal,
    _short_id,
    _write_jsonl,
)
from infoview_data.search_utils import (
    canonical_hash as _canonical_hash,
    continuation_separator as _continuation_separator,
    source_prefix_bytes as _source_prefix_bytes,
)
from infoview_data.shards import _atomic_write_json, _atomic_write_text
from infoview_data.token_audit import DEFAULT_FINAL_DATASET, DEFAULT_FINAL_INDEX
from infoview_data.transition_pilot import derive_transition_outcome


SEARCH_SCHEMA_VERSION = "1.0.0"
DEFAULT_SEARCH_SOURCE = (
    PROJECT_ROOT / "data" / "intermediate" / "reprover_full" / "checkpoints.jsonl"
)
DEFAULT_SEARCH_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "reprover_search_smoke"
)
DEFAULT_SEARCH_REPORT = PROJECT_ROOT / "reports" / "reprover_search_smoke.md"
DEFAULT_SEARCH_SEED = "reprover-search-smoke-v1"
SPLITS = ("train", "validation", "test")
LABELS = ("error", "unchanged", "changed_open", "closed")

SearchGenerator = Callable[
    [list[str], int], tuple[list[list[str]], dict[str, Any]]
]
SearchEvaluator = Callable[
    [list[dict[str, Any]], int], list[dict[str, Any]]
]


def _state_path(directory: Path) -> Path:
    return directory / "state.json"


def _theorems_path(directory: Path) -> Path:
    return directory / "theorems.jsonl"


def _pending_path(directory: Path, round_index: int) -> Path:
    return directory / "rounds" / f"round-{round_index:02d}-proposals.json"


def _results_path(directory: Path, round_index: int) -> Path:
    return directory / "rounds" / f"round-{round_index:02d}-results.jsonl"


def _goal_state_text(lean_output: dict[str, Any]) -> str:
    return "\n\n".join(_render_goal(goal) for goal in lean_output["goals"])


def _goal_state_hash(lean_output: dict[str, Any]) -> str:
    encoded = json.dumps(
        lean_output["goals"],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _split_targets(count: int) -> dict[str, int]:
    if count <= 0:
        raise ValueError("The theorem count must be positive")
    validation = round(count * 0.1)
    test = round(count * 0.1)
    train = count - validation - test
    if train <= 0:
        return {"train": count, "validation": 0, "test": 0}
    return {"train": train, "validation": validation, "test": test}


def select_search_theorems(
    source_file: Path = DEFAULT_SEARCH_SOURCE,
    *,
    count: int = 200,
    seed: str = DEFAULT_SEARCH_SEED,
) -> list[dict[str, Any]]:
    """Select distinct start-of-proof theorems before observing search outcomes."""
    by_split: dict[str, dict[str, dict[str, Any]]] = {
        split: {} for split in SPLITS
    }
    for checkpoint in _read_jsonl(source_file):
        split = checkpoint.get("split")
        if (
            split in by_split
            and checkpoint.get("phase") == "start"
            and checkpoint.get("cursor", {}).get("token_text") == "by"
        ):
            parent_id = checkpoint["parent_id"]
            previous = by_split[split].get(parent_id)
            if previous is None or checkpoint["checkpoint_id"] < previous["checkpoint_id"]:
                by_split[split][parent_id] = checkpoint

    selected = []
    targets = _split_targets(count)
    for split in SPLITS:
        candidates = list(by_split[split].values())
        target = targets[split]
        if len(candidates) < target:
            raise ValueError(
                f"Only {len(candidates)} start checkpoints are available in {split}; "
                f"cannot select {target}"
            )
        if target:
            selected.extend(
                _balanced_checkpoint_sample(
                    candidates, target, f"{seed}:{split}"
                )
            )
    selected.sort(key=lambda item: (SPLITS.index(item["split"]), item["parent_id"]))
    return selected


def _load_qwen_prefixes(
    checkpoints: list[dict[str, Any]],
    dataset_directory: Path,
    index_directory: Path,
) -> dict[str, str]:
    needed = {checkpoint["source_record_id"] for checkpoint in checkpoints}
    found: dict[str, str] = {}
    for split in SPLITS:
        model_path = dataset_directory / f"{split}.jsonl"
        index_path = index_directory / f"{split}.index.jsonl"
        if not model_path.is_file() or not index_path.is_file():
            raise ValueError(f"Missing final dataset pair for {split}")
        with model_path.open(encoding="utf-8") as model_stream, index_path.open(
            encoding="utf-8"
        ) as index_stream:
            for model_line, index_line in zip(model_stream, index_stream, strict=True):
                index = json.loads(index_line)
                source_id = index.get("source_id")
                if index.get("source_kind") == "positive" and source_id in needed:
                    found[source_id] = json.loads(model_line)["input"]
    missing = needed - set(found)
    if missing:
        raise ValueError(
            f"Could not find model-facing prefixes for {len(missing)} checkpoints"
        )
    return found


def prepare_reprover_search(
    source_file: Path = DEFAULT_SEARCH_SOURCE,
    directory: Path = DEFAULT_SEARCH_DIRECTORY,
    *,
    theorem_count: int = 200,
    candidates_per_state: int = 5,
    max_expansions: int = 8,
    seed: str = DEFAULT_SEARCH_SEED,
    qwen_prefixes: dict[str, str] | None = None,
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
) -> dict[str, Any]:
    """Freeze a proof-disjoint theorem sample and initialize search frontiers."""
    if candidates_per_state <= 0 or max_expansions <= 0:
        raise ValueError("Candidate and expansion counts must be positive")
    destination = directory.expanduser().resolve()
    if _state_path(destination).exists():
        raise ValueError(f"A search run already exists at {_state_path(destination)}")
    checkpoints = select_search_theorems(
        source_file, count=theorem_count, seed=seed
    )
    prefixes = qwen_prefixes or _load_qwen_prefixes(
        checkpoints, dataset_directory, index_directory
    )
    prepared = []
    searches = []
    for checkpoint in checkpoints:
        checkpoint = dict(checkpoint)
        checkpoint["qwen_code_prefix"] = prefixes[checkpoint["source_record_id"]]
        prepared.append(checkpoint)
        root_output = checkpoint["original_lean_output"]
        root_hash = _goal_state_hash(root_output)
        root_id = _short_id("reprover-search-node", checkpoint["checkpoint_id"], "root")
        searches.append(
            {
                "search_id": _short_id(
                    "reprover-search", checkpoint["checkpoint_id"], seed
                ),
                "checkpoint_id": checkpoint["checkpoint_id"],
                "parent_id": checkpoint["parent_id"],
                "split": checkpoint["split"],
                "area": checkpoint["area"],
                "status": "active",
                "terminal_reason": None,
                "solved_by": None,
                "seen_state_sha256": [root_hash],
                "frontier": [
                    {
                        "node_id": root_id,
                        "depth": 0,
                        "path_ranks": [],
                        "source_additions": [],
                        "qwen_code": checkpoint["qwen_code_prefix"],
                        "current_state": checkpoint["model_input"],
                        "lean_output": root_output,
                        "state_sha256": root_hash,
                    }
                ],
                "expansions": [],
            }
        )
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "rounds").mkdir(parents=True, exist_ok=True)
    _write_jsonl(_theorems_path(destination), prepared)
    config = {
        "source_file": str(source_file.expanduser().resolve()),
        "theorem_count": theorem_count,
        "candidates_per_state": candidates_per_state,
        "max_expansions": max_expansions,
        "seed": seed,
        "model": {
            "name": DEFAULT_REPROVER_MODEL,
            "revision": DEFAULT_REPROVER_REVISION,
        },
        "generation": {
            "method": "deterministic_beam_search",
            "batch_size": 4,
            "max_input_tokens": 2300,
            "max_state_utf8_bytes": 2299,
            "max_new_tokens": 128,
        },
        "lean_batch_size": 50,
        "search": {
            "method": "bounded_best_first",
            "one_node_expanded_per_theorem_per_round": True,
            "priority": "depth_then_reprover_rank_path",
        },
    }
    state = {
        "schema_version": SEARCH_SCHEMA_VERSION,
        "experiment": "reprover_midproof_transition_smoke",
        "round": 0,
        "config": config,
        "config_sha256": _canonical_hash(config),
        "searches": searches,
    }
    _atomic_write_json(_state_path(destination), state)
    return state


def _node_priority(node: dict[str, Any]) -> tuple[Any, ...]:
    return (node["depth"], tuple(node["path_ranks"]), node["node_id"])


def _selected_frontier_nodes(state: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    selected = []
    byte_limit = state["config"]["generation"]["max_state_utf8_bytes"]
    max_expansions = state["config"]["max_expansions"]
    for search in state["searches"]:
        if search["status"] != "active":
            continue
        if len(search["expansions"]) >= max_expansions:
            search["status"] = "max_expansions"
            search["terminal_reason"] = "max_expansions_reached"
            continue
        eligible = [
            node
            for node in search["frontier"]
            if len(node["current_state"].encode("utf-8")) <= byte_limit
        ]
        if not eligible:
            search["status"] = "dead_end"
            search["terminal_reason"] = (
                "frontier_states_exceed_reprover_limit"
                if search["frontier"]
                else "frontier_exhausted"
            )
            continue
        selected.append((search, min(eligible, key=_node_priority)))
    return selected


def generate_reprover_search_round(
    directory: Path = DEFAULT_SEARCH_DIRECTORY,
    *,
    round_index: int,
    device: str = "auto",
    generator: SearchGenerator | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    destination = directory.expanduser().resolve()
    state_path = _state_path(destination)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if state["round"] != round_index:
        raise ValueError(f"Search is ready for round {state['round']}, not {round_index}")
    pending_path = _pending_path(destination, round_index)
    if pending_path.exists():
        pending = json.loads(pending_path.read_text(encoding="utf-8"))
        if pending["state_sha256"] != _canonical_hash(state):
            raise ValueError("Existing proposals belong to another search state")
        return pending

    selected = _selected_frontier_nodes(state)
    _atomic_write_json(state_path, state)
    checkpoints = {
        item["checkpoint_id"]: item
        for item in _read_jsonl(_theorems_path(destination))
    }
    states = [node["current_state"] for _, node in selected]
    candidate_count = state["config"]["candidates_per_state"]
    if not states:
        generated, metadata = [], {"skipped": "no_active_searches"}
    elif generator is not None:
        generated, metadata = generator(states, candidate_count)
    else:
        generation = state["config"]["generation"]
        model = state["config"]["model"]
        generated, metadata = _default_reprover_generation(
            states,
            candidate_count,
            model_name=model["name"],
            revision=model["revision"],
            batch_size=generation["batch_size"],
            device_name=device,
            max_input_tokens=generation["max_input_tokens"],
            max_new_tokens=generation["max_new_tokens"],
            generation_method="beam",
            temperature=1.0,
            top_p=0.95,
            seed=0,
            progress=progress,
        )
    if len(generated) != len(selected):
        raise ValueError("ReProver returned the wrong number of state batches")

    expansions = []
    for (search, node), raw_tactics in zip(selected, generated, strict=True):
        seen = set()
        proposals = []
        separator = _continuation_separator(
            checkpoints[search["checkpoint_id"]],
            node["depth"],
        )
        expansion_id = _short_id(
            "reprover-search-expansion", search["search_id"], node["node_id"]
        )
        for rank, raw_tactic in enumerate(raw_tactics, start=1):
            tactic = _clean_reprover_tactic(raw_tactic)
            if tactic in seen:
                continue
            seen.add(tactic)
            proposals.append(
                {
                    "proposal_id": _short_id(
                        "reprover-search-proposal", expansion_id, rank, raw_tactic
                    ),
                    "expansion_id": expansion_id,
                    "search_id": search["search_id"],
                    "checkpoint_id": search["checkpoint_id"],
                    "parent_id": search["parent_id"],
                    "node_id": node["node_id"],
                    "rank": rank,
                    "raw_tactic": raw_tactic,
                    "tactic": tactic,
                    "separator": separator,
                    "input_code": node["qwen_code"] + separator + tactic,
                    "model": metadata,
                }
            )
        expansions.append(
            {
                "expansion_id": expansion_id,
                "search_id": search["search_id"],
                "node": node,
                "proposals": proposals,
            }
        )
    pending = {
        "schema_version": SEARCH_SCHEMA_VERSION,
        "round": round_index,
        "state_sha256": _canonical_hash(state),
        "config_sha256": state["config_sha256"],
        "expansions": expansions,
    }
    _atomic_write_json(pending_path, pending)
    return pending


def _attempt_source(
    checkpoint: dict[str, Any], node: dict[str, Any], proposal: dict[str, Any]
) -> bytes:
    prefix = _source_prefix_bytes(checkpoint)
    additions = "".join(node["source_additions"])
    candidate = proposal["separator"] + proposal["tactic"]
    return prefix + (additions + candidate).encode("utf-8")


def _apply_search_round(
    state: dict[str, Any],
    pending: dict[str, Any],
    evaluated: list[dict[str, Any]],
) -> None:
    searches = {search["search_id"]: search for search in state["searches"]}
    results = {result["proposal_id"]: result for result in evaluated}
    max_expansions = state["config"]["max_expansions"]
    for pending_expansion in pending["expansions"]:
        search = searches[pending_expansion["search_id"]]
        node = pending_expansion["node"]
        search["frontier"] = [
            item for item in search["frontier"] if item["node_id"] != node["node_id"]
        ]
        candidate_results = [
            results[proposal["proposal_id"]]
            for proposal in pending_expansion["proposals"]
        ]
        expansion = {
            "expansion_id": pending_expansion["expansion_id"],
            "node": node,
            "candidates": candidate_results,
        }
        search["expansions"].append(expansion)

        closed = [
            result
            for result in candidate_results
            if result["outcome"]["outcome_label"] == "closed"
        ]
        if closed:
            winner = min(closed, key=lambda item: item["rank"])
            search["status"] = "solved"
            search["terminal_reason"] = "proof_closed"
            search["solved_by"] = winner["proposal_id"]
            search["frontier"] = []
            continue

        for result in candidate_results:
            if result["outcome"]["outcome_label"] != "changed_open":
                continue
            after = result["after_lean_output"]
            state_hash = _goal_state_hash(after)
            if state_hash in search["seen_state_sha256"]:
                result["search_successor"] = "repeated_state_not_added"
                continue
            search["seen_state_sha256"].append(state_hash)
            child = {
                "node_id": _short_id(
                    "reprover-search-node", result["proposal_id"], state_hash
                ),
                "depth": node["depth"] + 1,
                "path_ranks": node["path_ranks"] + [result["rank"]],
                "source_additions": node["source_additions"]
                + [result["separator"] + result["tactic"]],
                "qwen_code": result["input_code"],
                "current_state": _goal_state_text(after),
                "lean_output": after,
                "state_sha256": state_hash,
            }
            search["frontier"].append(child)
            result["search_successor"] = child["node_id"]

        search["frontier"].sort(key=_node_priority)
        if len(search["expansions"]) >= max_expansions:
            search["status"] = "max_expansions"
            search["terminal_reason"] = "max_expansions_reached"
        elif not search["frontier"]:
            search["status"] = "dead_end"
            search["terminal_reason"] = "frontier_exhausted"
    state["round"] += 1


def evaluate_reprover_search_round(
    directory: Path = DEFAULT_SEARCH_DIRECTORY,
    *,
    round_index: int,
    evaluator: SearchEvaluator | None = None,
    progress: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    destination = directory.expanduser().resolve()
    state_path = _state_path(destination)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if state["round"] > round_index:
        return _read_jsonl(_results_path(destination, round_index))
    if state["round"] != round_index:
        raise ValueError(f"Search is ready for round {state['round']}, not {round_index}")
    pending = json.loads(_pending_path(destination, round_index).read_text())
    if pending["state_sha256"] != _canonical_hash(state):
        raise ValueError("Pending proposals do not match current search state")
    checkpoints = {
        item["checkpoint_id"]: item for item in _read_jsonl(_theorems_path(destination))
    }
    attempts = []
    empty_results: dict[str, dict[str, Any]] = {}
    proposal_lookup = {}
    for expansion in pending["expansions"]:
        node = expansion["node"]
        for proposal in expansion["proposals"]:
            proposal_lookup[proposal["proposal_id"]] = (proposal, node)
            if not proposal["tactic"]:
                empty_results[proposal["proposal_id"]] = {
                    "lean_output": None,
                    "system_error": None,
                }
                continue
            checkpoint = checkpoints[proposal["checkpoint_id"]]
            source = _attempt_source(checkpoint, node, proposal)
            attempts.append(
                {
                    **proposal,
                    "_source_bytes": source,
                    "_declaration_start": checkpoint["source"]["declaration_start_byte"],
                    "_source_file": checkpoint["source"]["file"],
                    "attempted_source_sha256": hashlib.sha256(source).hexdigest(),
                }
            )
    check = evaluator or _default_lean_evaluation
    responses = check(attempts, state["config"]["lean_batch_size"]) if attempts else []
    if len(responses) != len(attempts):
        raise ValueError("Lean evaluator returned the wrong number of responses")
    response_by_id = {
        attempt["proposal_id"]: {
            **response,
            "attempted_source_sha256": attempt["attempted_source_sha256"],
        }
        for attempt, response in zip(attempts, responses, strict=True)
    }
    evaluated = []
    for proposal_id, (proposal, node) in proposal_lookup.items():
        response = (
            response_by_id[proposal_id]
            if proposal_id in response_by_id
            else empty_results[proposal_id]
        )
        after = response.get("lean_output")
        outcome = derive_transition_outcome(
            proposal["tactic"],
            node["lean_output"],
            after,
            response.get("system_error"),
        )
        evaluated.append(
            {
                **proposal,
                "before_lean_output": node["lean_output"],
                "after_lean_output": after,
                "outcome": outcome,
                "system_error": response.get("system_error"),
                "attempted_source_sha256": response.get("attempted_source_sha256"),
            }
        )
    _write_jsonl(_results_path(destination, round_index), evaluated)
    _apply_search_round(state, pending, evaluated)
    _atomic_write_json(state_path, state)
    if progress:
        statuses = Counter(search["status"] for search in state["searches"])
        progress(f"Round {round_index} complete: {dict(sorted(statuses.items()))}")
    return evaluated


def _render_report(summary: dict[str, Any]) -> str:
    lines = [
        "# ReProver mid-proof transition smoke test",
        "",
        "A bounded ReProver-guided search was run from a theorem sample chosen",
        "before observing outcomes. One genuine non-initial search state was",
        "selected per eligible theorem, and every distinct ReProver proposal at",
        "that state was retained.",
        "",
        f"- Theorems searched: {summary['counts']['theorems']:,}",
        f"- Theorems yielding a sampled middle state: {summary['counts']['selected_states']:,}",
        f"- Transition examples: {summary['counts']['examples']:,}",
        f"- Theorems solved: {summary['counts']['solved_theorems']:,}",
        "",
        "## Four-way labels",
        "",
    ]
    for label in LABELS:
        lines.append(f"- `{label}`: {summary['counts']['labels'].get(label, 0):,}")
    lines.extend(["", "## Search outcomes", ""])
    for status, count in summary["counts"]["search_statuses"].items():
        lines.append(f"- `{status}`: {count:,}")
    lines.append("")
    return "\n".join(lines)


def finalize_reprover_search(
    directory: Path = DEFAULT_SEARCH_DIRECTORY,
    *,
    report_file: Path = DEFAULT_SEARCH_REPORT,
) -> dict[str, Any]:
    destination = directory.expanduser().resolve()
    state = json.loads(_state_path(destination).read_text(encoding="utf-8"))
    if state["round"] < state["config"]["max_expansions"]:
        raise ValueError("The configured search rounds have not all completed")
    examples = []
    selected_states = []
    labels: Counter[str] = Counter()
    split_counts: dict[str, Counter[str]] = defaultdict(Counter)
    seed = state["config"]["seed"]
    for search in state["searches"]:
        eligible = [
            expansion
            for expansion in search["expansions"]
            if expansion["node"]["depth"] >= 1
        ]
        if not eligible:
            continue
        selected = min(
            eligible,
            key=lambda item: hashlib.sha256(
                f"{seed}\x1f{search['parent_id']}\x1f{item['expansion_id']}".encode()
            ).hexdigest(),
        )
        selected_states.append(
            {
                "search_id": search["search_id"],
                "parent_id": search["parent_id"],
                "split": search["split"],
                "area": search["area"],
                "expansion_id": selected["expansion_id"],
                "node_id": selected["node"]["node_id"],
                "depth": selected["node"]["depth"],
                "candidate_count": len(selected["candidates"]),
            }
        )
        for candidate in selected["candidates"]:
            label = candidate["outcome"]["outcome_label"]
            if label not in LABELS or candidate.get("system_error") is not None:
                continue
            labels[label] += 1
            split_counts[search["split"]][label] += 1
            examples.append(
                {
                    "schema_version": SEARCH_SCHEMA_VERSION,
                    "example_id": candidate["proposal_id"],
                    "search_id": search["search_id"],
                    "parent_id": search["parent_id"],
                    "split": search["split"],
                    "area": search["area"],
                    "expansion_id": selected["expansion_id"],
                    "node_id": selected["node"]["node_id"],
                    "node_depth": selected["node"]["depth"],
                    "rank": candidate["rank"],
                    "tactic": candidate["tactic"],
                    "input_code": candidate["input_code"],
                    "before_lean_output": candidate["before_lean_output"],
                    "after_lean_output": candidate["after_lean_output"],
                    "outcome_label": label,
                    "attempted_source_sha256": candidate["attempted_source_sha256"],
                }
            )
    _write_jsonl(destination / "selected_states.jsonl", selected_states)
    _write_jsonl(destination / "examples.jsonl", examples)
    _write_jsonl(destination / "searches.jsonl", state["searches"])
    statuses = Counter(search["status"] for search in state["searches"])
    summary = {
        "schema_version": SEARCH_SCHEMA_VERSION,
        "experiment": state["experiment"],
        "config": state["config"],
        "counts": {
            "theorems": len(state["searches"]),
            "selected_states": len(selected_states),
            "examples": len(examples),
            "solved_theorems": statuses["solved"],
            "labels": dict(sorted(labels.items())),
            "search_statuses": dict(sorted(statuses.items())),
        },
        "splits": {
            split: {
                "selected_states": sum(
                    item["split"] == split for item in selected_states
                ),
                "examples": sum(item["split"] == split for item in examples),
                "labels": dict(sorted(split_counts[split].items())),
            }
            for split in SPLITS
        },
    }
    _atomic_write_json(destination / "summary.json", summary)
    _atomic_write_text(report_file.expanduser().resolve(), _render_report(summary))
    return summary


def search_status(directory: Path = DEFAULT_SEARCH_DIRECTORY) -> dict[str, Any]:
    state = json.loads(_state_path(directory.expanduser().resolve()).read_text())
    return {
        "round": state["round"],
        "max_expansions": state["config"]["max_expansions"],
        "statuses": dict(
            sorted(Counter(search["status"] for search in state["searches"]).items())
        ),
        "expanded_states": sum(
            len(search["expansions"]) for search in state["searches"]
        ),
        "frontier_states": sum(len(search["frontier"]) for search in state["searches"]),
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "generate", "evaluate", "finalize", "status"))
    parser.add_argument("--source", type=Path, default=DEFAULT_SEARCH_SOURCE)
    parser.add_argument("--directory", type=Path, default=DEFAULT_SEARCH_DIRECTORY)
    parser.add_argument("--round", type=int)
    parser.add_argument("--theorem-count", type=int, default=200)
    parser.add_argument("--candidates", type=int, default=5)
    parser.add_argument("--max-expansions", type=int, default=8)
    parser.add_argument("--device", default="auto")
    return parser


def main() -> None:
    args = _parser().parse_args()
    if args.stage == "prepare":
        state = prepare_reprover_search(
            args.source,
            args.directory,
            theorem_count=args.theorem_count,
            candidates_per_state=args.candidates,
            max_expansions=args.max_expansions,
        )
        print(json.dumps({"theorems": len(state["searches"]), "round": 0}, sort_keys=True))
    elif args.stage == "generate":
        if args.round is None:
            raise SystemExit("--round is required for generation")
        pending = generate_reprover_search_round(
            args.directory,
            round_index=args.round,
            device=args.device,
            progress=lambda message: print(message, flush=True),
        )
        print(json.dumps({"expansions": len(pending["expansions"])}, sort_keys=True))
    elif args.stage == "evaluate":
        if args.round is None:
            raise SystemExit("--round is required for evaluation")
        results = evaluate_reprover_search_round(
            args.directory,
            round_index=args.round,
            progress=lambda message: print(message, flush=True),
        )
        print(json.dumps({"results": len(results)}, sort_keys=True))
    elif args.stage == "finalize":
        summary = finalize_reprover_search(args.directory)
        print(json.dumps(summary["counts"], sort_keys=True))
    else:
        print(json.dumps(search_status(args.directory), sort_keys=True))


if __name__ == "__main__":
    main()

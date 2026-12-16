"""Extract and validate hidden representations for the active-goal probe."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable, Iterable, Protocol

from infoview_data.annotations import derive_active_goal_label
from infoview_data.extract import PROJECT_ROOT
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file
from infoview_data.token_audit import (
    DEFAULT_FINAL_DATASET,
    DEFAULT_FINAL_INDEX,
    format_prompt,
)


PROBE_ACTIVATION_SCHEMA_VERSION = "1.0.0"
DEFAULT_PILOT_ACTIVATION_ROOT = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "active_goal_probe"
    / "activations"
    / "pilot"
)
DEFAULT_PILOT_ACTIVATION_VALIDATION = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "active_goal_probe"
    / "pilot_activation_validation.json"
)
DEFAULT_PILOT_ACTIVATION_REPORT = (
    PROJECT_ROOT / "reports" / "active_goal_probe_pilot_activations.md"
)
DEFAULT_FULL_ACTIVATION_ROOT = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "active_goal_probe"
    / "activations"
    / "full"
)
DEFAULT_FULL_ACTIVATION_VALIDATION = (
    PROJECT_ROOT
    / "data"
    / "intermediate"
    / "active_goal_probe"
    / "full_activation_validation.json"
)
DEFAULT_FULL_ACTIVATION_REPORT = (
    PROJECT_ROOT / "reports" / "active_goal_probe_full_activations.md"
)


class ActivationRuntime(Protocol):
    metadata: dict[str, Any]

    def extract(self, prompts: list[str]) -> tuple[Any, list[int]]:
        """Return [batch, representations, hidden] activations and token lengths."""


def _jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.expanduser().resolve().open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {path}:{line_number}") from error


def _input_sha256(input_text: str) -> str:
    return hashlib.sha256(input_text.encode()).hexdigest()


def _load_selected_inputs(
    manifest_file: Path,
    dataset_directory: Path,
    index_directory: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    manifest = list(_jsonl(manifest_file))
    if not manifest:
        raise ValueError("Activation manifest is empty")
    split_values = {record.get("split") for record in manifest}
    if len(split_values) != 1:
        raise ValueError("Activation manifest must contain exactly one split")
    split = split_values.pop()
    if split not in {"validation", "test"}:
        raise ValueError("Probe activations may use validation or test only")
    example_ids = [record.get("example_id") for record in manifest]
    if any(not isinstance(example_id, str) for example_id in example_ids):
        raise ValueError("Every manifest record needs a string example_id")
    if len(set(example_ids)) != len(example_ids):
        raise ValueError("Activation manifest contains duplicate example IDs")
    row_indexes = [record.get("row_index") for record in manifest]
    if any(not isinstance(index, int) or index < 0 for index in row_indexes):
        raise ValueError("Every manifest record needs a nonnegative row_index")
    if len(set(row_indexes)) != len(row_indexes):
        raise ValueError("Activation manifest contains duplicate row indexes")

    dataset_file = dataset_directory / f"{split}.jsonl"
    index_file = index_directory / f"{split}.index.jsonl"
    if not dataset_file.is_file() or not index_file.is_file():
        raise ValueError(f"Missing final dataset or index for {split}")
    dataset = list(_jsonl(dataset_file))
    indexes = list(_jsonl(index_file))
    if len(dataset) != len(indexes):
        raise ValueError(f"Dataset/index length mismatch for {split}")

    selected = []
    for manifest_record in manifest:
        row_index = manifest_record["row_index"]
        if row_index >= len(dataset):
            raise ValueError(
                f"Manifest row {row_index} is outside the {split} dataset"
            )
        record = dataset[row_index]
        index = indexes[row_index]
        example_id = manifest_record["example_id"]
        if index.get("example_id") != example_id:
            raise ValueError(f"Example ID mismatch at {split} row {row_index}")
        for field in ("parent_id", "source_kind", "split"):
            if index.get(field) != manifest_record.get(field):
                raise ValueError(f"{field} mismatch for {example_id}")
        if _input_sha256(record["input"]) != manifest_record.get("input_sha256"):
            raise ValueError(f"Input hash mismatch for {example_id}")
        expected_label = int(derive_active_goal_label(record["target"]))
        if expected_label != manifest_record.get("label"):
            raise ValueError(f"Lean label mismatch for {example_id}")
        selected.append(
            {
                "manifest": manifest_record,
                "prompt": format_prompt(record["input"]),
            }
        )
    selected.sort(
        key=lambda item: (
            item["manifest"]["prompt_tokens"],
            item["manifest"]["example_id"],
        )
    )
    return selected, {
        "split": split,
        "manifest_sha256": _sha256_file(manifest_file),
        "dataset_sha256": _sha256_file(dataset_file),
        "index_sha256": _sha256_file(index_file),
    }


class _HuggingFaceActivationRuntime:
    def __init__(self, model_name: str, device: str):
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer
        except ImportError as error:
            raise RuntimeError(
                "Install probe dependencies with `pip install -e '.[probe]'`"
            ) from error
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested but no CUDA GPU is available")
        self._torch = torch
        self._device = device
        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        if self._tokenizer.eos_token_id is None:
            raise ValueError("The selected tokenizer has no EOS token")
        self._tokenizer.pad_token = self._tokenizer.eos_token
        self._tokenizer.padding_side = "left"
        dtype = torch.bfloat16 if device == "cuda" else torch.float32
        self._model = AutoModel.from_pretrained(model_name, dtype=dtype).to(device)
        self._model.eval()
        layer_count = int(self._model.config.num_hidden_layers)
        hidden_size = int(self._model.config.hidden_size)
        self.metadata = {
            "requested_model": model_name,
            "resolved_name_or_path": getattr(
                self._model.config, "_name_or_path", None
            ),
            "resolved_revision": getattr(self._model.config, "_commit_hash", None),
            "model_class": type(self._model).__name__,
            "tokenizer_class": type(self._tokenizer).__name__,
            "torch_version": torch.__version__,
            "device": (
                torch.cuda.get_device_name(0) if device == "cuda" else device
            ),
            "compute_dtype": str(dtype).removeprefix("torch."),
            "saved_dtype": "float16",
            "transformer_layers": layer_count,
            "representation_count": layer_count + 1,
            "hidden_size": hidden_size,
            "representations": [
                {"index": 0, "kind": "embedding"},
                *[
                    {
                        "index": index,
                        "kind": "transformer_layer",
                        "transformer_layer": index,
                    }
                    for index in range(1, layer_count + 1)
                ],
            ],
            "position": "final_nonpadding_prompt_token",
        }

    def extract(self, prompts: list[str]) -> tuple[Any, list[int]]:
        encoded = self._tokenizer(
            prompts,
            return_tensors="pt",
            padding=True,
            add_special_tokens=False,
            truncation=False,
        )
        lengths = encoded["attention_mask"].sum(dim=1).tolist()
        encoded = {key: value.to(self._device) for key, value in encoded.items()}
        with self._torch.inference_mode():
            outputs = self._model(
                **encoded,
                output_hidden_states=True,
                use_cache=False,
                return_dict=True,
            )
        hidden_states = outputs.hidden_states
        if hidden_states is None:
            raise RuntimeError("Model did not return hidden states")
        if len(hidden_states) != self.metadata["representation_count"]:
            raise ValueError("Unexpected hidden-state count from the model")
        activations = self._torch.stack(
            [state[:, -1, :] for state in hidden_states], dim=1
        )
        activations = activations.to(dtype=self._torch.float16).cpu().numpy()
        return activations, [int(length) for length in lengths]


def _write_numpy(path: Path, array: Any) -> None:
    import numpy as np

    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as stream:
        np.save(stream, array, allow_pickle=False)
    os.replace(temporary, path)


def _validate_existing_shards(output_directory: Path, state: dict[str, Any]) -> None:
    expected_start = 0
    for shard in state.get("shards", []):
        if shard["start"] != expected_start:
            raise ValueError("Activation state has noncontiguous shards")
        activation_file = output_directory / shard["activations_file"]
        metadata_file = output_directory / shard["metadata_file"]
        if not activation_file.is_file() or not metadata_file.is_file():
            raise ValueError("Activation state references a missing shard")
        if _sha256_file(activation_file) != shard["activations_sha256"]:
            raise ValueError("Activation shard checksum mismatch")
        if _sha256_file(metadata_file) != shard["metadata_sha256"]:
            raise ValueError("Activation metadata checksum mismatch")
        expected_start = shard["end"]
    if expected_start != state.get("completed_records", 0):
        raise ValueError("Activation state completed count is inconsistent")


def extract_active_goal_probe_activations(
    manifest_file: Path,
    output_directory: Path,
    *,
    model_name: str,
    model_key: str,
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    batch_size: int = 16,
    shard_size: int = 256,
    device: str = "cuda",
    runtime_factory: Callable[[str, str], ActivationRuntime] | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Extract final-prompt-token hidden states into resumable NumPy shards."""
    if batch_size <= 0 or shard_size <= 0:
        raise ValueError("Batch and shard sizes must be positive")
    selected, source = _load_selected_inputs(
        manifest_file, dataset_directory, index_directory
    )
    output_directory = output_directory.expanduser().resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    state_file = output_directory / "state.json"
    signature = {
        "manifest_sha256": source["manifest_sha256"],
        "dataset_sha256": source["dataset_sha256"],
        "index_sha256": source["index_sha256"],
        "model_key": model_key,
        "requested_model": model_name,
        "expected_records": len(selected),
        "order": "prompt_tokens_then_example_id",
        "position": "final_nonpadding_prompt_token",
    }
    state = None
    if state_file.is_file():
        state = json.loads(state_file.read_text(encoding="utf-8"))
        for key, expected in signature.items():
            if state.get("signature", {}).get(key) != expected:
                raise ValueError(f"Existing activation state differs on {key}")
        _validate_existing_shards(output_directory, state)
        if state.get("state") == "complete":
            return state

    make_runtime = runtime_factory or _HuggingFaceActivationRuntime
    runtime = make_runtime(model_name, device)
    model_metadata = runtime.metadata
    if state is None:
        state = {
            "schema_version": PROBE_ACTIVATION_SCHEMA_VERSION,
            "state": "in_progress",
            "signature": signature,
            "source": source,
            "model": model_metadata,
            "completed_records": 0,
            "shards": [],
        }
        _atomic_write_json(state_file, state)
    elif state.get("model") != model_metadata:
        raise ValueError("Existing activation state uses different model metadata")

    import numpy as np

    completed = state["completed_records"]
    while completed < len(selected):
        end = min(completed + shard_size, len(selected))
        chunk = selected[completed:end]
        activation_batches = []
        observed_lengths = []
        for offset in range(0, len(chunk), batch_size):
            batch = chunk[offset : offset + batch_size]
            activations, lengths = runtime.extract(
                [item["prompt"] for item in batch]
            )
            array = np.asarray(activations)
            expected_shape = (
                len(batch),
                model_metadata["representation_count"],
                model_metadata["hidden_size"],
            )
            if array.shape != expected_shape:
                raise ValueError(
                    f"Activation batch has shape {array.shape}, expected "
                    f"{expected_shape}"
                )
            if array.dtype != np.float16:
                array = array.astype(np.float16)
            if len(lengths) != len(batch):
                raise ValueError("Runtime returned the wrong number of token lengths")
            for item, observed in zip(batch, lengths, strict=True):
                expected = item["manifest"]["prompt_tokens"]
                if observed != expected:
                    raise ValueError(
                        f"Tokenizer length mismatch for "
                        f"{item['manifest']['example_id']}: "
                        f"manifest={expected}, runtime={observed}"
                    )
            activation_batches.append(array)
            observed_lengths.extend(lengths)
        shard_array = np.concatenate(activation_batches, axis=0)
        shard_number = len(state["shards"])
        activation_name = f"shard-{shard_number:05d}.npy"
        metadata_name = f"shard-{shard_number:05d}.jsonl"
        activation_file = output_directory / activation_name
        metadata_file = output_directory / metadata_name
        _write_numpy(activation_file, shard_array)
        metadata_rows = [
            {
                **item["manifest"],
                "activation_row": row,
                "activation_shard": shard_number,
            }
            for row, item in enumerate(chunk)
        ]
        _atomic_write_text(
            metadata_file,
            "".join(
                json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                for row in metadata_rows
            ),
        )
        descriptor = {
            "shard": shard_number,
            "start": completed,
            "end": end,
            "records": len(chunk),
            "shape": list(shard_array.shape),
            "dtype": str(shard_array.dtype),
            "minimum_prompt_tokens": min(observed_lengths),
            "maximum_prompt_tokens": max(observed_lengths),
            "activations_file": activation_name,
            "activations_sha256": _sha256_file(activation_file),
            "metadata_file": metadata_name,
            "metadata_sha256": _sha256_file(metadata_file),
        }
        state["shards"].append(descriptor)
        completed = end
        state["completed_records"] = completed
        _atomic_write_json(state_file, state)
        if progress is not None:
            progress(
                f"{model_key} {source['split']}: "
                f"extracted {completed}/{len(selected)} examples"
            )
    state["state"] = "complete"
    state["activation_shape"] = [
        len(selected),
        model_metadata["representation_count"],
        model_metadata["hidden_size"],
    ]
    _atomic_write_json(state_file, state)
    return state


def _activation_metadata(output_directory: Path, state: dict[str, Any]) -> list[dict]:
    _validate_existing_shards(output_directory, state)
    records = []
    for shard in state["shards"]:
        records.extend(_jsonl(output_directory / shard["metadata_file"]))
    if len(records) != state["completed_records"]:
        raise ValueError("Activation metadata count does not match its state")
    return records


def _render_validation_report(
    summary: dict[str, Any], *, experiment_name: str
) -> str:
    lines = [
        f"# Active-goal probe {experiment_name} activation validation",
        "",
        "The base and SFT models processed the same frozen Lean inputs. Each "
        "saved row contains the final-prompt-token representation from the "
        "embedding and every transformer layer.",
        "",
        "| Split | Examples per model | Representations | Hidden size |",
        "|---|---:|---:|---:|",
    ]
    for split, values in summary["splits"].items():
        lines.append(
            f"| {split} | {values['records']:,} | "
            f"{values['representation_count']} | {values['hidden_size']:,} |"
        )
    lines.extend(
        [
            "",
            "## Integrity checks",
            "",
            f"- Every extraction complete: "
            f"**{summary['quality_gate']['all_complete']}**",
            f"- Base/SFT example order identical: "
            f"**{summary['quality_gate']['example_order_identical']}**",
            f"- Base/SFT labels identical: "
            f"**{summary['quality_gate']['labels_identical']}**",
            f"- Base/SFT input hashes identical: "
            f"**{summary['quality_gate']['input_hashes_identical']}**",
            f"- Representation shapes compatible: "
            f"**{summary['quality_gate']['shapes_compatible']}**",
        ]
    )
    return "\n".join(lines) + "\n"


def validate_active_goal_probe_activations(
    activation_root: Path,
    summary_file: Path,
    report_file: Path,
    *,
    experiment_name: str,
) -> dict[str, Any]:
    """Validate complete, aligned base/SFT activation artifacts."""
    split_summaries = {}
    checks = {
        "all_complete": True,
        "example_order_identical": True,
        "labels_identical": True,
        "input_hashes_identical": True,
        "shapes_compatible": True,
    }
    artifacts = {}
    for split in ("validation", "test"):
        states = {}
        metadata = {}
        artifacts[split] = {}
        for model_key in ("base", "sft"):
            directory = activation_root / model_key / split
            state_file = directory / "state.json"
            if not state_file.is_file():
                raise ValueError(f"Missing activation state: {state_file}")
            state = json.loads(state_file.read_text(encoding="utf-8"))
            states[model_key] = state
            checks["all_complete"] &= state.get("state") == "complete"
            metadata[model_key] = _activation_metadata(directory, state)
            artifacts[split][model_key] = {
                "state": str(state_file),
                "state_sha256": _sha256_file(state_file),
            }
        base_rows = metadata["base"]
        sft_rows = metadata["sft"]
        checks["example_order_identical"] &= [
            row["example_id"] for row in base_rows
        ] == [row["example_id"] for row in sft_rows]
        checks["labels_identical"] &= [row["label"] for row in base_rows] == [
            row["label"] for row in sft_rows
        ]
        checks["input_hashes_identical"] &= [
            row["input_sha256"] for row in base_rows
        ] == [row["input_sha256"] for row in sft_rows]
        base_shape = states["base"].get("activation_shape")
        sft_shape = states["sft"].get("activation_shape")
        checks["shapes_compatible"] &= base_shape == sft_shape
        split_summaries[split] = {
            "records": len(base_rows),
            "representation_count": base_shape[1],
            "hidden_size": base_shape[2],
            "base_model": states["base"]["model"],
            "sft_model": states["sft"]["model"],
        }
    if not all(checks.values()):
        failed = [name for name, passed in checks.items() if not passed]
        raise ValueError(
            f"{experiment_name.title()} activation validation failed: "
            f"{', '.join(failed)}"
        )
    summary = {
        "schema_version": PROBE_ACTIVATION_SCHEMA_VERSION,
        "state": "complete",
        "experiment": experiment_name,
        "splits": split_summaries,
        "quality_gate": checks,
        "artifacts": artifacts,
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    _atomic_write_text(
        report_file.expanduser().resolve(),
        _render_validation_report(summary, experiment_name=experiment_name),
    )
    return summary


def validate_active_goal_probe_pilot_activations(
    activation_root: Path = DEFAULT_PILOT_ACTIVATION_ROOT,
    summary_file: Path = DEFAULT_PILOT_ACTIVATION_VALIDATION,
    report_file: Path = DEFAULT_PILOT_ACTIVATION_REPORT,
) -> dict[str, Any]:
    """Validate complete, aligned base/SFT pilot activation artifacts."""
    return validate_active_goal_probe_activations(
        activation_root,
        summary_file,
        report_file,
        experiment_name="pilot",
    )


def validate_active_goal_probe_full_activations(
    activation_root: Path = DEFAULT_FULL_ACTIVATION_ROOT,
    summary_file: Path = DEFAULT_FULL_ACTIVATION_VALIDATION,
    report_file: Path = DEFAULT_FULL_ACTIVATION_REPORT,
) -> dict[str, Any]:
    """Validate complete, aligned base/SFT full activation artifacts."""
    return validate_active_goal_probe_activations(
        activation_root,
        summary_file,
        report_file,
        experiment_name="full",
    )

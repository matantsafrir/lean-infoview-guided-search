"""Prepare and run a small full-weight Qwen SFT smoke experiment."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Sequence
import hashlib
import inspect
import json
import os
from pathlib import Path
from typing import Any, Callable

from infoview_data.extract import PROJECT_ROOT
from infoview_data.shards import _atomic_write_json, _atomic_write_text, _sha256_file
from infoview_data.token_audit import (
    DEFAULT_FINAL_DATASET,
    DEFAULT_FINAL_INDEX,
    DEFAULT_TOKEN_AUDIT_SUMMARY,
    DEFAULT_TOKENIZER_MODEL,
    format_prompt,
)


SFT_SCHEMA_VERSION = "1.0.0"
DEFAULT_SFT_SEED = "qwen2.5-coder-3b-full-sft-smoke-v1"
DEFAULT_SFT_DIRECTORY = PROJECT_ROOT / "data" / "intermediate" / "qwen_sft_smoke"
DEFAULT_SFT_SAMPLE = DEFAULT_SFT_DIRECTORY / "train.jsonl"
DEFAULT_SFT_INDEX = DEFAULT_SFT_DIRECTORY / "train.index.jsonl"
DEFAULT_SFT_SAMPLE_SUMMARY = DEFAULT_SFT_DIRECTORY / "sample_summary.json"
DEFAULT_SFT_ARTIFACT_DIRECTORY = PROJECT_ROOT / "artifacts" / "qwen_sft_smoke"
DEFAULT_SFT_FINAL_MODEL = DEFAULT_SFT_ARTIFACT_DIRECTORY / "final"
DEFAULT_SFT_TRAINING_SUMMARY = DEFAULT_SFT_ARTIFACT_DIRECTORY / "training_summary.json"
DEFAULT_SFT_COUNT = 4096
DEFAULT_SFT_MAX_SEQUENCE_LENGTH = 2048
DEFAULT_SFT_MAX_STEPS = 100
DEFAULT_SFT_LEARNING_RATE = 2e-5
DEFAULT_SFT_GRADIENT_ACCUMULATION = 8
DEFAULT_STRESS_DIRECTORY = (
    PROJECT_ROOT / "data" / "intermediate" / "qwen_sft_4gpu_stress"
)
DEFAULT_STRESS_SAMPLE = DEFAULT_STRESS_DIRECTORY / "train.jsonl"
DEFAULT_STRESS_INDEX = DEFAULT_STRESS_DIRECTORY / "train.index.jsonl"
DEFAULT_STRESS_SUMMARY = DEFAULT_STRESS_DIRECTORY / "sample_summary.json"
DEFAULT_STRESS_ARTIFACT_DIRECTORY = PROJECT_ROOT / "artifacts" / "qwen_sft_4gpu_stress"
DEFAULT_STRESS_COUNT = 20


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
    _atomic_write_text(
        path.expanduser().resolve(),
        "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            for record in records
        ),
    )


def _selection_key(example_id: str, seed: str) -> str:
    return hashlib.sha256(f"{seed}\0{example_id}".encode()).hexdigest()


def encode_sft_record(
    record: dict[str, str], tokenizer: Any, max_sequence_length: int
) -> dict[str, list[int]]:
    """Encode one causal example while masking every prompt token from loss."""
    if set(record) != {"input", "target"}:
        raise ValueError("SFT records may contain only input and target")
    prompt_ids = tokenizer(
        format_prompt(record["input"]),
        add_special_tokens=False,
    )["input_ids"]
    target_ids = tokenizer(
        record["target"],
        add_special_tokens=False,
    )["input_ids"] + [tokenizer.eos_token_id]
    input_ids = prompt_ids + target_ids
    if len(input_ids) > max_sequence_length:
        raise ValueError(
            f"SFT example has {len(input_ids)} tokens, above "
            f"{max_sequence_length}"
        )
    return {
        "input_ids": input_ids,
        "attention_mask": [1] * len(input_ids),
        "labels": [-100] * len(prompt_ids) + target_ids,
    }


def _model_record(record: dict[str, Any]) -> dict[str, str]:
    """Copy only the two fields that are allowed to reach the model."""
    if not isinstance(record.get("input"), str) or not isinstance(
        record.get("target"), str
    ):
        raise ValueError("Every SFT record requires string input and target fields")
    return {"input": record["input"], "target": record["target"]}


def _combined_length(record: dict[str, str], tokenizer: Any) -> int:
    encoded = encode_sft_record(record, tokenizer, 10**9)
    return len(encoded["input_ids"])


def prepare_sft_sample(
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    output_file: Path = DEFAULT_SFT_SAMPLE,
    output_index_file: Path = DEFAULT_SFT_INDEX,
    summary_file: Path = DEFAULT_SFT_SAMPLE_SUMMARY,
    *,
    model_name: str = DEFAULT_TOKENIZER_MODEL,
    count: int = DEFAULT_SFT_COUNT,
    max_sequence_length: int = DEFAULT_SFT_MAX_SEQUENCE_LENGTH,
    seed: str = DEFAULT_SFT_SEED,
    tokenizer_loader: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Freeze a reproducible training-only sample that fits the smoke limit."""
    if count <= 0 or max_sequence_length <= 0:
        raise ValueError("Sample count and sequence limit must be positive")
    if tokenizer_loader is None:
        try:
            from transformers import AutoTokenizer
        except ImportError as error:
            raise RuntimeError(
                "Install tokenizer dependencies with `pip install -e '.[tokenizer]'`"
            ) from error
        tokenizer_loader = AutoTokenizer.from_pretrained
    tokenizer = tokenizer_loader(model_name)
    if tokenizer.eos_token_id is None:
        raise ValueError("The selected tokenizer has no EOS token")

    dataset_file = dataset_directory / "train.jsonl"
    index_file = index_directory / "train.index.jsonl"
    records = _read_jsonl(dataset_file)
    indexes = _read_jsonl(index_file)
    if len(records) != len(indexes):
        raise ValueError("Training dataset and index have different lengths")
    candidates = []
    for record, index in zip(records, indexes, strict=True):
        if index["split"] != "train":
            raise ValueError("SFT sample may use the training split only")
        candidates.append(
            (_selection_key(index["example_id"], seed), record, index)
        )
    candidates.sort(key=lambda item: item[0])

    selected_records = []
    selected_indexes = []
    over_limit = 0
    considered = 0
    for _key, record, index in candidates:
        considered += 1
        length = _combined_length(record, tokenizer)
        if length > max_sequence_length:
            over_limit += 1
            continue
        selected_records.append(record)
        selected_indexes.append(
            {
                "schema_version": SFT_SCHEMA_VERSION,
                "example_id": index["example_id"],
                "parent_id": index["parent_id"],
                "source_kind": index["source_kind"],
                "split": "train",
                "combined_tokens": length,
            }
        )
        if len(selected_records) == count:
            break
    if len(selected_records) != count:
        raise ValueError("Not enough training records fit the sequence limit")

    _write_jsonl(output_file, selected_records)
    _write_jsonl(output_index_file, selected_indexes)
    source_counts = Counter(item["source_kind"] for item in selected_indexes)
    lengths = sorted(item["combined_tokens"] for item in selected_indexes)
    summary = {
        "schema_version": SFT_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "full_weight_sft_smoke",
        "model": model_name,
        "selection": {
            "method": "smallest_seeded_sha256_among_fitting_examples",
            "seed": seed,
            "split": "train",
            "count": count,
            "max_sequence_length": max_sequence_length,
            "candidates_considered": considered,
            "candidates_over_limit": over_limit,
        },
        "counts": {
            "records": len(selected_records),
            "parents": len({item["parent_id"] for item in selected_indexes}),
            "source_kinds": dict(sorted(source_counts.items())),
        },
        "combined_tokens": {
            "minimum": lengths[0],
            "median": lengths[len(lengths) // 2],
            "maximum": lengths[-1],
        },
        "source": {
            "dataset_sha256": _sha256_file(dataset_file),
            "index_sha256": _sha256_file(index_file),
        },
        "artifacts": {
            "training_file": str(output_file),
            "training_sha256": _sha256_file(output_file),
            "index_file": str(output_index_file),
            "index_sha256": _sha256_file(output_index_file),
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    return summary


def prepare_sft_stress_sample(
    dataset_directory: Path = DEFAULT_FINAL_DATASET,
    index_directory: Path = DEFAULT_FINAL_INDEX,
    audit_file: Path = DEFAULT_TOKEN_AUDIT_SUMMARY,
    output_file: Path = DEFAULT_STRESS_SAMPLE,
    output_index_file: Path = DEFAULT_STRESS_INDEX,
    summary_file: Path = DEFAULT_STRESS_SUMMARY,
    *,
    count: int = DEFAULT_STRESS_COUNT,
    max_sequence_length: int = 8192,
) -> dict[str, Any]:
    """Freeze the longest training examples for a worst-case memory test."""
    if count <= 0 or max_sequence_length <= 0:
        raise ValueError("Stress count and sequence limit must be positive")
    dataset_file = dataset_directory / "train.jsonl"
    index_file = index_directory / "train.index.jsonl"
    audit = json.loads(audit_file.expanduser().resolve().read_text(encoding="utf-8"))
    audit_artifacts = audit["artifacts"]["train"]
    if _sha256_file(dataset_file) != audit_artifacts["dataset_sha256"]:
        raise ValueError("Token audit does not match the current training dataset")
    if _sha256_file(index_file) != audit_artifacts["index_sha256"]:
        raise ValueError("Token audit does not match the current training index")

    longest = [
        item for item in audit["longest_examples"] if item["split"] == "train"
    ]
    if len(longest) < count:
        raise ValueError("Token audit does not contain enough long training examples")
    chosen = longest[:count]
    if chosen[0]["combined_tokens"] > max_sequence_length:
        raise ValueError("Longest training example exceeds the stress-test limit")
    chosen_ids = {item["example_id"] for item in chosen}
    records_by_id: dict[str, dict[str, str]] = {}
    indexes_by_id: dict[str, dict[str, Any]] = {}
    records = _read_jsonl(dataset_file)
    indexes = _read_jsonl(index_file)
    if len(records) != len(indexes):
        raise ValueError("Training dataset and index have different lengths")
    for record, index in zip(records, indexes, strict=True):
        if index["example_id"] in chosen_ids:
            records_by_id[index["example_id"]] = record
            indexes_by_id[index["example_id"]] = index
    if set(records_by_id) != chosen_ids or set(indexes_by_id) != chosen_ids:
        raise ValueError("A stress-test example is absent from the training split")

    output_records = [records_by_id[item["example_id"]] for item in chosen]
    output_indexes = [
        {
            "schema_version": SFT_SCHEMA_VERSION,
            "example_id": item["example_id"],
            "parent_id": indexes_by_id[item["example_id"]]["parent_id"],
            "source_kind": indexes_by_id[item["example_id"]]["source_kind"],
            "split": "train",
            "combined_tokens": item["combined_tokens"],
        }
        for item in chosen
    ]
    _write_jsonl(output_file, output_records)
    _write_jsonl(output_index_file, output_indexes)
    lengths = [item["combined_tokens"] for item in chosen]
    summary = {
        "schema_version": SFT_SCHEMA_VERSION,
        "state": "complete",
        "purpose": "four_gpu_long_sequence_stress_test",
        "selection": {
            "method": "longest_training_examples_from_full_token_audit",
            "count": count,
            "max_sequence_length": max_sequence_length,
        },
        "counts": {
            "records": len(output_records),
            "parents": len({item["parent_id"] for item in output_indexes}),
            "source_kinds": dict(
                sorted(Counter(item["source_kind"] for item in output_indexes).items())
            ),
        },
        "combined_tokens": {
            "minimum": min(lengths),
            "maximum": max(lengths),
        },
        "source": {
            "audit_file": str(audit_file),
            "audit_sha256": _sha256_file(audit_file),
            "dataset_sha256": _sha256_file(dataset_file),
            "index_sha256": _sha256_file(index_file),
        },
        "artifacts": {
            "training_file": str(output_file),
            "training_sha256": _sha256_file(output_file),
            "index_file": str(output_index_file),
            "index_sha256": _sha256_file(output_index_file),
        },
    }
    _atomic_write_json(summary_file.expanduser().resolve(), summary)
    return summary


def _training_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a full-weight SFT experiment")
    parser.add_argument("--train", type=Path, default=DEFAULT_SFT_SAMPLE)
    parser.add_argument("--validation", type=Path)
    parser.add_argument("--model", default=DEFAULT_TOKENIZER_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_SFT_ARTIFACT_DIRECTORY)
    parser.add_argument("--max-steps", type=int, default=DEFAULT_SFT_MAX_STEPS)
    parser.add_argument("--num-train-epochs", type=float, default=1.0)
    parser.add_argument(
        "--max-sequence-length",
        type=int,
        default=DEFAULT_SFT_MAX_SEQUENCE_LENGTH,
    )
    parser.add_argument(
        "--gradient-accumulation-steps",
        type=int,
        default=DEFAULT_SFT_GRADIENT_ACCUMULATION,
    )
    parser.add_argument("--learning-rate", type=float, default=DEFAULT_SFT_LEARNING_RATE)
    parser.add_argument("--seed", type=int, default=1729)
    parser.add_argument("--expected-world-size", type=int, default=2)
    parser.add_argument("--purpose", default="full_weight_sft_smoke")
    parser.add_argument("--logging-steps", type=int, default=5)
    parser.add_argument("--save-steps", type=int, default=0)
    parser.add_argument("--eval-steps", type=int, default=0)
    parser.add_argument("--save-total-limit", type=int, default=3)
    parser.add_argument("--resume-from-checkpoint", type=Path)
    parser.add_argument("--load-best-model-at-end", action="store_true")
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="check the installed training API without loading the model",
    )
    return parser


def _training_argument_values(args: argparse.Namespace, output: Path) -> dict[str, Any]:
    has_validation = args.validation is not None
    save_enabled = args.save_steps > 0
    eval_enabled = has_validation and args.eval_steps > 0
    values = {
        "output_dir": str(output / "trainer"),
        "max_steps": args.max_steps,
        "num_train_epochs": args.num_train_epochs,
        "per_device_train_batch_size": 1,
        "gradient_accumulation_steps": args.gradient_accumulation_steps,
        "learning_rate": args.learning_rate,
        "lr_scheduler_type": "cosine",
        "warmup_steps": 0.05,
        "weight_decay": 0.01,
        "max_grad_norm": 1.0,
        "bf16": True,
        "logging_strategy": "steps",
        "logging_steps": args.logging_steps,
        "save_strategy": "steps" if save_enabled else "no",
        "save_total_limit": args.save_total_limit,
        "eval_strategy": "steps" if eval_enabled else "no",
        "load_best_model_at_end": args.load_best_model_at_end,
        "report_to": "none",
        "remove_unused_columns": False,
        "dataloader_num_workers": 0,
        "seed": args.seed,
        "data_seed": args.seed,
        "fsdp": True,
        "fsdp_config": {
            "version": 2,
            "reshard_after_forward": True,
            "cpu_offload": False,
            "activation_checkpointing": True,
            "cpu_ram_efficient_loading": False,
            "state_dict_type": "FULL_STATE_DICT",
            "auto_wrap_policy": "TRANSFORMER_BASED_WRAP",
            "transformer_layer_cls_to_wrap": ["Qwen2DecoderLayer"],
        },
    }
    if save_enabled:
        values["save_steps"] = args.save_steps
    if eval_enabled:
        values["eval_steps"] = args.eval_steps
    if args.load_best_model_at_end:
        values["metric_for_best_model"] = "eval_loss"
        values["greater_is_better"] = False
    return values


def run_full_sft_smoke(argv: Sequence[str] | None = None) -> int:
    """Entrypoint launched under torchrun with two processes."""
    args = _training_parser().parse_args(argv)
    if args.max_steps == 0 or args.max_steps < -1:
        raise ValueError("Max steps must be positive or -1 for epoch-based training")
    if args.max_steps == -1 and args.num_train_epochs <= 0:
        raise ValueError("Epoch-based training requires a positive epoch count")
    if (
        args.gradient_accumulation_steps <= 0
        or args.expected_world_size <= 0
        or args.logging_steps <= 0
        or args.save_steps < 0
        or args.eval_steps < 0
        or args.save_total_limit <= 0
    ):
        raise ValueError("Training counts and limits are invalid")
    if args.eval_steps > 0 and args.validation is None:
        raise ValueError("Evaluation steps require a validation file")
    if args.load_best_model_at_end:
        if args.validation is None or args.eval_steps <= 0 or args.save_steps <= 0:
            raise ValueError(
                "Best-model loading requires validation, evaluation, and saving"
            )
        if args.eval_steps != args.save_steps:
            raise ValueError("Evaluation and save steps must match")
    try:
        import torch
        from torch.utils.data import Dataset
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            Trainer,
            TrainingArguments,
        )
    except ImportError as error:
        raise RuntimeError(
            "Install SFT dependencies with `pip install -e '.[sft]'`"
        ) from error
    output = args.output.expanduser().resolve()
    training_argument_values = _training_argument_values(args, output)
    supported_arguments = inspect.signature(TrainingArguments).parameters
    unsupported_arguments = sorted(
        set(training_argument_values) - set(supported_arguments)
    )
    if unsupported_arguments:
        raise RuntimeError(
            "Installed Transformers does not support training arguments: "
            + ", ".join(unsupported_arguments)
        )
    if args.preflight_only:
        print("SFT training API preflight passed", flush=True)
        return 0
    if not torch.cuda.is_available():
        raise RuntimeError("Full SFT requires CUDA GPUs")
    world_size = int(os.environ.get("WORLD_SIZE", "1"))
    if world_size != args.expected_world_size:
        raise RuntimeError(
            f"This configuration requires {args.expected_world_size} GPUs, "
            f"got {world_size}"
        )

    records = [_model_record(record) for record in _read_jsonl(args.train)]
    validation_records = (
        [_model_record(record) for record in _read_jsonl(args.validation)]
        if args.validation is not None
        else []
    )
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.eos_token_id is None:
        raise ValueError("The model tokenizer has no EOS token")
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"
    encoded = [
        encode_sft_record(record, tokenizer, args.max_sequence_length)
        for record in records
    ]
    encoded_validation = [
        encode_sft_record(record, tokenizer, args.max_sequence_length)
        for record in validation_records
    ]

    class EncodedDataset(Dataset):
        def __init__(self, items):
            self.items = items

        def __len__(self):
            return len(self.items)

        def __getitem__(self, index):
            return self.items[index]

    def collate(batch):
        width = max(len(item["input_ids"]) for item in batch)
        input_ids = []
        attention_masks = []
        labels = []
        for item in batch:
            padding = width - len(item["input_ids"])
            input_ids.append(
                item["input_ids"] + [tokenizer.pad_token_id] * padding
            )
            attention_masks.append(item["attention_mask"] + [0] * padding)
            labels.append(item["labels"] + [-100] * padding)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(attention_masks, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
        }

    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        dtype=torch.bfloat16,
    )
    model.config.use_cache = False
    trainable_parameters = sum(
        parameter.numel() for parameter in model.parameters() if parameter.requires_grad
    )
    total_parameters = sum(parameter.numel() for parameter in model.parameters())
    if trainable_parameters != total_parameters:
        raise ValueError("Smoke test must update every model parameter")

    final_model = output / "final"
    training_args = TrainingArguments(**training_argument_values)
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=EncodedDataset(encoded),
        eval_dataset=(
            EncodedDataset(encoded_validation) if encoded_validation else None
        ),
        data_collator=collate,
    )
    resume_checkpoint = (
        str(args.resume_from_checkpoint.expanduser().resolve())
        if args.resume_from_checkpoint is not None
        else None
    )
    result = trainer.train(resume_from_checkpoint=resume_checkpoint)
    trainer.model.config.use_cache = True
    trainer.save_model(str(final_model))
    trainer.accelerator.wait_for_everyone()
    if trainer.is_world_process_zero():
        tokenizer.save_pretrained(final_model)
        summary = {
            "schema_version": SFT_SCHEMA_VERSION,
            "state": "complete",
            "purpose": args.purpose,
            "base_model": args.model,
            "world_size": world_size,
            "total_parameters": total_parameters,
            "trainable_parameters": trainable_parameters,
            "all_parameters_trainable": trainable_parameters == total_parameters,
            "training_records": len(records),
            "validation_records": len(validation_records),
            "configuration": {
                "max_steps": args.max_steps,
                "num_train_epochs": args.num_train_epochs,
                "per_device_batch_size": 1,
                "gradient_accumulation_steps": args.gradient_accumulation_steps,
                "effective_batch_size": world_size
                * args.gradient_accumulation_steps,
                "max_sequence_length": args.max_sequence_length,
                "learning_rate": args.learning_rate,
                "dtype": "bfloat16",
                "fsdp": "full_shard",
                "activation_checkpointing": True,
                "save_steps": args.save_steps,
                "eval_steps": args.eval_steps,
                "save_total_limit": args.save_total_limit,
                "load_best_model_at_end": args.load_best_model_at_end,
                "resumed_from_checkpoint": resume_checkpoint,
            },
            "metrics": result.metrics,
            "log_history": trainer.state.log_history,
            "artifacts": {
                "final_model": str(final_model),
                "training_data_sha256": _sha256_file(args.train),
                "validation_data_sha256": (
                    _sha256_file(args.validation)
                    if args.validation is not None
                    else None
                ),
            },
        }
        _atomic_write_json(output / "training_summary.json", summary)
        print("Full-weight SFT training complete", flush=True)
        print(f"Final model: {final_model}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_full_sft_smoke())

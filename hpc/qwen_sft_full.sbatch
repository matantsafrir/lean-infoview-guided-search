#!/bin/bash
#SBATCH --job-name=qwen-sft-full
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --gres=gpu:2
#SBATCH --time=47:30:00
#SBATCH --output=logs/qwen-sft-full-%j.out
#SBATCH --error=logs/qwen-sft-full-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export HF_HOME="${TOOLS_DIR}/huggingface"
PYTHON_ENV="${TOOLS_DIR}/python"
TRAIN_FILE="data/processed/final/train.jsonl"
VALIDATION_FILE="data/intermediate/qwen_pretrained_baseline/sample.jsonl"
OUTPUT_DIR="artifacts/qwen_sft_full"
PREDICTIONS_FILE="data/intermediate/qwen_sft_full/predictions.jsonl"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" "${OUTPUT_DIR}/trainer" \
    data/intermediate/qwen_sft_full reports

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f "${TRAIN_FILE}" ]]; then
    echo "Missing final training split" >&2
    exit 1
fi
if [[ ! -f "${VALIDATION_FILE}" ]]; then
    echo "Missing frozen validation sample" >&2
    exit 1
fi

train_count="$(wc -l < "${TRAIN_FILE}")"
validation_count="$(wc -l < "${VALIDATION_FILE}")"
if [[ "${train_count}" -ne 156113 ]]; then
    echo "Expected 156113 training examples, found ${train_count}" >&2
    exit 1
fi
if [[ "${validation_count}" -ne 200 ]]; then
    echo "Expected 200 validation examples, found ${validation_count}" >&2
    exit 1
fi
train_sha256="$(sha256sum "${TRAIN_FILE}" | cut -d' ' -f1)"
validation_sha256="$(sha256sum "${VALIDATION_FILE}" | cut -d' ' -f1)"
if [[ "${train_sha256}" != "02ec6baa07c97aaad388cf9601fabdbddbb844aba8dd7b432bbe189eac8a0f71" ]]; then
    echo "Final training split checksum mismatch" >&2
    exit 1
fi
if [[ "${validation_sha256}" != "7944b139e7351c6cc4ae81505f8457990090c873ffd67ea2b3b0bddd7cac0b27" ]]; then
    echo "Frozen validation sample checksum mismatch" >&2
    exit 1
fi

echo "host=$(hostname)"
echo "gpus=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "train_count=${train_count}"
echo "validation_count=${validation_count}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[sft]"
"${PYTHON_ENV}/bin/python" -m infoview_data.sft \
    --preflight-only \
    --validation "${VALIDATION_FILE}" \
    --max-steps -1 \
    --num-train-epochs 3 \
    --save-steps 1000 \
    --eval-steps 1000 \
    --load-best-model-at-end

if [[ ! -f "${OUTPUT_DIR}/training_summary.json" ]]; then
    latest_checkpoint="$(
        find "${OUTPUT_DIR}/trainer" -mindepth 2 -maxdepth 2 \
            -name trainer_state.json -print \
            | sed 's|/trainer_state.json$||' \
            | sort -V \
            | tail -n 1
    )"
    resume_arguments=()
    if [[ -n "${latest_checkpoint}" ]]; then
        echo "resuming_from=${latest_checkpoint}"
        resume_arguments=(--resume-from-checkpoint "${latest_checkpoint}")
    else
        echo "resuming_from=none"
    fi

    "${PYTHON_ENV}/bin/torchrun" \
        --standalone \
        --nproc_per_node=2 \
        -m infoview_data.sft \
        --train "${TRAIN_FILE}" \
        --validation "${VALIDATION_FILE}" \
        --model Qwen/Qwen2.5-Coder-3B \
        --output "${OUTPUT_DIR}" \
        --max-steps -1 \
        --num-train-epochs 3 \
        --max-sequence-length 8192 \
        --gradient-accumulation-steps 8 \
        --learning-rate 2e-5 \
        --logging-steps 25 \
        --save-steps 1000 \
        --eval-steps 1000 \
        --save-total-limit 3 \
        --load-best-model-at-end \
        --expected-world-size 2 \
        --purpose full_dataset_three_epoch_sft \
        "${resume_arguments[@]}"
else
    echo "Training summary already exists; preserving completed full run"
fi

test -f "${OUTPUT_DIR}/training_summary.json"

"${PYTHON_ENV}/bin/infoview-data" generate-qwen-baseline \
    --sample "${VALIDATION_FILE}" \
    --output "${PREDICTIONS_FILE}" \
    --model "${OUTPUT_DIR}/final" \
    --batch-size 4 \
    --max-new-tokens 1024

"${PYTHON_ENV}/bin/infoview-data" evaluate-qwen-baseline \
    --sample "${VALIDATION_FILE}" \
    --predictions "${PREDICTIONS_FILE}" \
    --summary data/intermediate/qwen_sft_full/summary.json \
    --report reports/qwen_sft_full.md \
    --purpose after_full_dataset_three_epoch_sft \
    --title "Qwen2.5-Coder-3B after full three-epoch SFT"

echo "Full three-epoch SFT and fixed validation evaluation complete"
echo "finished=$(date --iso-8601=seconds)"

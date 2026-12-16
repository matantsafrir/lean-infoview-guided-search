#!/bin/bash
#SBATCH --job-name=qwen-sft-smoke
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --gres=gpu:2
#SBATCH --time=06:00:00
#SBATCH --output=logs/qwen-sft-smoke-%j.out
#SBATCH --error=logs/qwen-sft-smoke-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export HF_HOME="${TOOLS_DIR}/huggingface"
PYTHON_ENV="${TOOLS_DIR}/python"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" artifacts/qwen_sft_smoke \
    data/intermediate/qwen_sft_smoke reports

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f data/intermediate/qwen_sft_smoke/train.jsonl ]]; then
    echo "Missing frozen SFT smoke sample" >&2
    exit 1
fi
if [[ ! -f data/intermediate/qwen_pretrained_baseline/sample.jsonl ]]; then
    echo "Missing frozen validation sample" >&2
    exit 1
fi

train_count="$(wc -l < data/intermediate/qwen_sft_smoke/train.jsonl)"
validation_count="$(wc -l < data/intermediate/qwen_pretrained_baseline/sample.jsonl)"
if [[ "${train_count}" -ne 4096 ]]; then
    echo "Expected 4096 smoke-training examples, found ${train_count}" >&2
    exit 1
fi
if [[ "${validation_count}" -ne 200 ]]; then
    echo "Expected 200 validation examples, found ${validation_count}" >&2
    exit 1
fi

echo "host=$(hostname)"
echo "gpus=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "train_count=${train_count}"
echo "validation_count=${validation_count}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[sft]"
"${PYTHON_ENV}/bin/python" -m infoview_data.sft --preflight-only

if [[ ! -f artifacts/qwen_sft_smoke/training_summary.json ]]; then
    "${PYTHON_ENV}/bin/torchrun" \
        --standalone \
        --nproc_per_node=2 \
        -m infoview_data.sft \
        --train data/intermediate/qwen_sft_smoke/train.jsonl \
        --model Qwen/Qwen2.5-Coder-3B \
        --output artifacts/qwen_sft_smoke \
        --max-steps 100 \
        --max-sequence-length 2048 \
        --gradient-accumulation-steps 8 \
        --learning-rate 2e-5
else
    echo "Training summary already exists; preserving completed checkpoint"
fi

"${PYTHON_ENV}/bin/infoview-data" generate-qwen-baseline \
    --sample data/intermediate/qwen_pretrained_baseline/sample.jsonl \
    --output data/intermediate/qwen_sft_smoke/predictions.jsonl \
    --model artifacts/qwen_sft_smoke/final \
    --batch-size 4 \
    --max-new-tokens 1024

"${PYTHON_ENV}/bin/infoview-data" evaluate-qwen-baseline \
    --sample data/intermediate/qwen_pretrained_baseline/sample.jsonl \
    --predictions data/intermediate/qwen_sft_smoke/predictions.jsonl \
    --summary data/intermediate/qwen_sft_smoke/summary.json \
    --report reports/qwen_sft_smoke.md \
    --purpose after_full_sft_smoke \
    --title "Qwen2.5-Coder-3B after full-SFT smoke training"

echo "finished=$(date --iso-8601=seconds)"

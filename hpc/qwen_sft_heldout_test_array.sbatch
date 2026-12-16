#!/bin/bash
#SBATCH --job-name=qwen-heldout-test
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --gres=gpu:1
#SBATCH --time=47:30:00
#SBATCH --array=0-1%2
#SBATCH --output=logs/qwen-heldout-test-%A_%a.out
#SBATCH --error=logs/qwen-heldout-test-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export HF_HOME="${TOOLS_DIR}/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

part="$(printf '%02d' "${SLURM_ARRAY_TASK_ID}")"
sample="data/intermediate/qwen_sft_heldout_test/shards/part-${part}.jsonl"
predictions="data/intermediate/qwen_sft_heldout_test/prediction_parts/part-${part}.jsonl"
model="artifacts/qwen_sft_full/final"

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" data/intermediate/qwen_sft_heldout_test/prediction_parts

test -x "${PYTHON_ENV}/bin/infoview-data"
test -f "${sample}"
test -f "${model}/model.safetensors"

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "array_job=${SLURM_ARRAY_JOB_ID}"
echo "array_task=${SLURM_ARRAY_TASK_ID}"
echo "sample=${sample}"
echo "sample_count=$(wc -l < "${sample}")"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" generate-qwen-baseline \
    --sample "${sample}" \
    --output "${predictions}" \
    --model "${model}" \
    --batch-size 4 \
    --max-new-tokens 2048

echo "predictions=$(wc -l < "${predictions}")"
echo "finished=$(date --iso-8601=seconds)"

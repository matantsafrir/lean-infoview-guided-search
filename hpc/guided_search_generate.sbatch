#!/bin/bash
#SBATCH --job-name=guided-search-generate
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --time=02:00:00
#SBATCH --output=logs/guided-search-generate-%A_%a.out
#SBATCH --error=logs/guided-search-generate-%A_%a.err

set -euo pipefail

: "${RUN_NAME:?Set RUN_NAME}"
: "${ROUND:?Set zero-based ROUND}"

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
RUN_DIR="data/intermediate/${RUN_NAME}"
export HF_HOME="${SCRATCH}/lean-infoview-tools/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}"

test -f "${RUN_DIR}/parts/part-$(printf '%02d' "${SLURM_ARRAY_TASK_ID}")/state.json"
test -f artifacts/qwen_sft_full/final/model.safetensors

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "run=${RUN_NAME}"
echo "part=${SLURM_ARRAY_TASK_ID}"
echo "round=${ROUND}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.guided_search generate \
    --directory "${RUN_DIR}" \
    --part "${SLURM_ARRAY_TASK_ID}" \
    --round "${ROUND}" \
    --device cuda

echo "finished=$(date --iso-8601=seconds)"

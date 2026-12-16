#!/bin/bash
#SBATCH --job-name=reprover-search-generate
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --gres=gpu:1
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-search-generate-%j.out
#SBATCH --error=logs/reprover-search-generate-%j.err

set -euo pipefail

: "${ROUND:?Submit with ROUND set to the zero-based search round}"

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export HF_HOME="${TOOLS_DIR}/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}"

test -x "${PYTHON_ENV}/bin/python"
test -f data/intermediate/reprover_search_smoke/state.json

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "round=${ROUND}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.reprover_search generate \
    --round "${ROUND}" \
    --device cuda

test -f "data/intermediate/reprover_search_smoke/rounds/round-$(printf '%02d' "${ROUND}")-proposals.json"

echo "finished=$(date --iso-8601=seconds)"

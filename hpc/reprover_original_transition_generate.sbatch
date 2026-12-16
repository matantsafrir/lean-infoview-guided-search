#!/bin/bash
#SBATCH --job-name=reprover-original-generate
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --gres=gpu:1
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-original-generate-%j.out
#SBATCH --error=logs/reprover-original-generate-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export HF_HOME="${TOOLS_DIR}/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false
RUN_DIR="data/intermediate/reprover_original_transition_smoke"

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}"

test -x "${PYTHON_ENV}/bin/infoview-data"
test "$(wc -l < "${RUN_DIR}/checkpoints.jsonl")" -eq 200

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" generate-reprover-pilot \
    --checkpoints "${RUN_DIR}/checkpoints.jsonl" \
    --output "${RUN_DIR}/beam_proposals.jsonl" \
    --candidates 5 \
    --batch-size 4 \
    --device cuda \
    --generation-method beam \
    --proposal-namespace original-transition-smoke

test "$(wc -l < "${RUN_DIR}/beam_proposals.jsonl")" -eq 1000

echo "proposals=1000"
echo "finished=$(date --iso-8601=seconds)"

#!/bin/bash
#SBATCH --job-name=reprover-original-full-generate
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --gres=gpu:1
#SBATCH --time=03:00:00
#SBATCH --output=logs/reprover-original-full-generate-%j.out
#SBATCH --error=logs/reprover-original-full-generate-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export HF_HOME="${TOOLS_DIR}/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false
RUN_DIR="data/intermediate/reprover_original_transition_full"

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}"

test -x "${PYTHON_ENV}/bin/infoview-data"
test "$(wc -l < "${RUN_DIR}/checkpoints.jsonl")" -eq 4123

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
    --proposal-namespace original-transition-full

proposal_count="$(wc -l < "${RUN_DIR}/beam_proposals.jsonl")"
if [[ "${proposal_count}" -ne 20615 ]]; then
    echo "Expected 20615 raw proposals; found ${proposal_count}" >&2
    exit 1
fi

echo "proposals=${proposal_count}"
echo "finished=$(date --iso-8601=seconds)"

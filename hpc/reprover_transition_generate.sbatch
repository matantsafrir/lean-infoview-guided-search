#!/bin/bash
#SBATCH --job-name=reprover-transition-generate
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --array=0-1%2
#SBATCH --output=logs/reprover-transition-generate-%A_%a.out
#SBATCH --error=logs/reprover-transition-generate-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export HF_HOME="${TOOLS_DIR}/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

RUN_DIR="data/intermediate/reprover_transition_pilot"
if [[ "${SLURM_ARRAY_TASK_ID}" -eq 0 ]]; then
    CHECKPOINTS="${RUN_DIR}/checkpoints_train.jsonl"
    PROPOSALS="${RUN_DIR}/sampled_train_proposals.jsonl"
    CANDIDATES=10
    SEED=20261204
    NAMESPACE="transition-sample-train-v1"
else
    CHECKPOINTS="${RUN_DIR}/checkpoints_heldout.jsonl"
    PROPOSALS="${RUN_DIR}/sampled_heldout_proposals.jsonl"
    CANDIDATES=40
    SEED=20261205
    NAMESPACE="transition-sample-heldout-v1"
fi

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" "${RUN_DIR}"

test -x "${PYTHON_ENV}/bin/infoview-data"
test -f "${CHECKPOINTS}"

checkpoint_count="$(wc -l < "${CHECKPOINTS}")"
expected_proposals="$((checkpoint_count * CANDIDATES))"

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "array_job=${SLURM_ARRAY_JOB_ID}"
echo "array_task=${SLURM_ARRAY_TASK_ID}"
echo "checkpoints=${checkpoint_count}"
echo "candidates_per_checkpoint=${CANDIDATES}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" generate-reprover-pilot \
    --checkpoints "${CHECKPOINTS}" \
    --output "${PROPOSALS}" \
    --device cuda \
    --batch-size 2 \
    --candidates "${CANDIDATES}" \
    --generation-method sample \
    --temperature 1.0 \
    --top-p 0.95 \
    --generation-seed "${SEED}" \
    --proposal-namespace "${NAMESPACE}"

proposal_count="$(wc -l < "${PROPOSALS}")"
if [[ "${proposal_count}" -ne "${expected_proposals}" ]]; then
    echo "Expected ${expected_proposals} proposals, found ${proposal_count}" >&2
    exit 1
fi

echo "proposals=${proposal_count}"
echo "finished=$(date --iso-8601=seconds)"

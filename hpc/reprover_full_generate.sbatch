#!/bin/bash
#SBATCH --job-name=reprover-full-generate
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --time=02:00:00
#SBATCH --output=logs/reprover-full-generate-%j.out
#SBATCH --error=logs/reprover-full-generate-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
export HF_HOME="${TOOLS_DIR}/huggingface"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

RUN_DIR="data/intermediate/reprover_full_new"
CHECKPOINTS="${RUN_DIR}/checkpoints.jsonl"
PROPOSALS="${RUN_DIR}/proposals.jsonl"

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" "${RUN_DIR}"

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f "${CHECKPOINTS}" ]]; then
    echo "Missing full-run checkpoints: ${CHECKPOINTS}" >&2
    exit 1
fi

checkpoint_count="$(wc -l < "${CHECKPOINTS}")"
expected_proposals="$((checkpoint_count * 5))"
if [[ "${checkpoint_count}" -ne 7588 ]]; then
    echo "Expected 7588 new checkpoints, found ${checkpoint_count}" >&2
    exit 1
fi

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "checkpoints=${checkpoint_count}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" generate-reprover-pilot \
    --checkpoints "${CHECKPOINTS}" \
    --output "${PROPOSALS}" \
    --device cuda \
    --batch-size 4 \
    --candidates 5

proposal_count="$(wc -l < "${PROPOSALS}")"
if [[ "${proposal_count}" -ne "${expected_proposals}" ]]; then
    echo "Expected ${expected_proposals} proposals, found ${proposal_count}" >&2
    exit 1
fi

echo "proposals=${proposal_count}"
echo "finished=$(date --iso-8601=seconds)"

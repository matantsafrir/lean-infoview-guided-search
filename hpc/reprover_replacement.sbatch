#!/bin/bash
#SBATCH --job-name=reprover-replacement
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-replacement-%j.out
#SBATCH --error=logs/reprover-replacement-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
export HF_HOME="${TOOLS_DIR}/huggingface"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

PILOT_DIR="data/intermediate/reprover_compatibility_replacement"
CHECKPOINTS="${PILOT_DIR}/checkpoints.jsonl"
PROPOSALS="${PILOT_DIR}/proposals.jsonl"
RESULTS="${PILOT_DIR}/results.jsonl"
SUMMARY="${PILOT_DIR}/summary.json"
REPORT="reports/reprover_compatibility_replacement.md"

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f "${PROJECT_DIR}/${CHECKPOINTS}" ]]; then
    echo "Missing replacement checkpoint: ${CHECKPOINTS}" >&2
    exit 1
fi

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" "${PILOT_DIR}" reports

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" generate-reprover-pilot \
    --checkpoints "${CHECKPOINTS}" \
    --output "${PROPOSALS}" \
    --device cuda \
    --batch-size 1 \
    --candidates 5

"${PYTHON_ENV}/bin/infoview-data" evaluate-reprover-pilot \
    --checkpoints "${CHECKPOINTS}" \
    --proposals "${PROPOSALS}" \
    --results "${RESULTS}" \
    --summary "${SUMMARY}" \
    --report "${REPORT}" \
    --lean-batch-size 5

echo "finished=$(date --iso-8601=seconds)"

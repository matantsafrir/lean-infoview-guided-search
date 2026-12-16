#!/bin/bash
#SBATCH --job-name=reprover-scale-evaluate
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=logs/reprover-scale-evaluate-%j.out
#SBATCH --error=logs/reprover-scale-evaluate-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
export INFOVIEW_LEAN_WORKERS=8

RUN_DIR="data/intermediate/reprover_scale_check"
CHECKPOINTS="${RUN_DIR}/checkpoints.jsonl"
PROPOSALS="${RUN_DIR}/proposals.jsonl"
RESULTS="${RUN_DIR}/results.jsonl"
SUMMARY="${RUN_DIR}/summary.json"
REPORT="reports/reprover_scale_check.md"

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f "${PROJECT_DIR}/${CHECKPOINTS}" ]]; then
    echo "Missing scale-check checkpoints: ${CHECKPOINTS}" >&2
    exit 1
fi
if [[ ! -f "${PROJECT_DIR}/${PROPOSALS}" ]]; then
    echo "Missing scale-check proposals: ${PROPOSALS}" >&2
    exit 1
fi

cd "${PROJECT_DIR}"
mkdir -p logs "${RUN_DIR}" reports

proposal_count="$(wc -l < "${PROPOSALS}")"
if [[ "${proposal_count}" -ne 5000 ]]; then
    echo "Expected 5000 proposals, found ${proposal_count}" >&2
    exit 1
fi

echo "host=$(hostname)"
echo "workers=${INFOVIEW_LEAN_WORKERS}"
echo "proposals=${proposal_count}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" evaluate-reprover-pilot \
    --checkpoints "${CHECKPOINTS}" \
    --proposals "${PROPOSALS}" \
    --results "${RESULTS}" \
    --summary "${SUMMARY}" \
    --report "${REPORT}" \
    --lean-batch-size 10

result_count="$(wc -l < "${RESULTS}")"
if [[ "${result_count}" -ne 5000 ]]; then
    echo "Expected 5000 results, found ${result_count}" >&2
    exit 1
fi

echo "results=${result_count}"
echo "finished=$(date --iso-8601=seconds)"

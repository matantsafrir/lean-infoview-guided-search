#!/bin/bash
#SBATCH --job-name=reprover-full-evaluate
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --array=0-15%8
#SBATCH --output=logs/reprover-full-evaluate-%A_%a.out
#SBATCH --error=logs/reprover-full-evaluate-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
export INFOVIEW_LEAN_WORKERS=4
export INFOVIEW_SKIP_LEAN_BUILD=1

RUN_DIR="data/intermediate/reprover_full_new"
PART_INDEX="$(printf '%02d' "${SLURM_ARRAY_TASK_ID}")"
PART_DIR="${RUN_DIR}/evaluation_parts/part-${PART_INDEX}"

cd "${PROJECT_DIR}"
mkdir -p logs "${PART_DIR}"

if [[ ! -f "${PART_DIR}/checkpoints.jsonl" ]]; then
    echo "Missing checkpoint part: ${PART_DIR}" >&2
    exit 1
fi
if [[ ! -f "${PART_DIR}/proposals.jsonl" ]]; then
    echo "Missing proposal part: ${PART_DIR}" >&2
    exit 1
fi

proposal_count="$(wc -l < "${PART_DIR}/proposals.jsonl")"
echo "host=$(hostname)"
echo "array_job=${SLURM_ARRAY_JOB_ID}"
echo "array_task=${SLURM_ARRAY_TASK_ID}"
echo "workers=${INFOVIEW_LEAN_WORKERS}"
echo "proposals=${proposal_count}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" evaluate-reprover-pilot \
    --checkpoints "${PART_DIR}/checkpoints.jsonl" \
    --proposals "${PART_DIR}/proposals.jsonl" \
    --results "${PART_DIR}/results.jsonl" \
    --summary "${PART_DIR}/summary.json" \
    --report "${PART_DIR}/report.md" \
    --lean-batch-size 50

result_count="$(wc -l < "${PART_DIR}/results.jsonl")"
if [[ "${result_count}" -ne "${proposal_count}" ]]; then
    echo "Expected ${proposal_count} results, found ${result_count}" >&2
    exit 1
fi

echo "results=${result_count}"
echo "finished=$(date --iso-8601=seconds)"

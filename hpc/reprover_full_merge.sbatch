#!/bin/bash
#SBATCH --job-name=reprover-full-merge
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-full-merge-%j.out
#SBATCH --error=logs/reprover-full-merge-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

NEW_DIR="data/intermediate/reprover_full_new"
FULL_DIR="data/intermediate/reprover_full"
OLD_DIR="data/intermediate/reprover_scale_check"

cd "${PROJECT_DIR}"
mkdir -p logs "${FULL_DIR}" reports

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" merge-reprover-evaluation \
    --checkpoints "${NEW_DIR}/checkpoints.jsonl" \
    --proposals "${NEW_DIR}/proposals.jsonl" \
    --parts "${NEW_DIR}/evaluation_parts" \
    --results "${NEW_DIR}/results.jsonl" \
    --summary "${NEW_DIR}/summary.json" \
    --report "reports/reprover_full_new.md"

"${PYTHON_ENV}/bin/infoview-data" combine-reprover-runs \
    --checkpoints "${FULL_DIR}/checkpoints.jsonl" \
    --run-dir "${OLD_DIR}" \
    --run-dir "${NEW_DIR}" \
    --proposals "${FULL_DIR}/proposals.jsonl" \
    --results "${FULL_DIR}/results.jsonl" \
    --summary "${FULL_DIR}/summary.json" \
    --report "reports/reprover_full.md"

checkpoint_count="$(wc -l < "${FULL_DIR}/checkpoints.jsonl")"
proposal_count="$(wc -l < "${FULL_DIR}/proposals.jsonl")"
result_count="$(wc -l < "${FULL_DIR}/results.jsonl")"
if [[ "${checkpoint_count}" -ne 8588 ]]; then
    echo "Expected 8588 complete checkpoints, found ${checkpoint_count}" >&2
    exit 1
fi
if [[ "${proposal_count}" -ne 42940 || "${result_count}" -ne 42940 ]]; then
    echo "Expected 42940 complete proposals/results, found " \
        "${proposal_count}/${result_count}" >&2
    exit 1
fi

echo "checkpoints=${checkpoint_count}"
echo "proposals=${proposal_count}"
echo "results=${result_count}"
echo "finished=$(date --iso-8601=seconds)"

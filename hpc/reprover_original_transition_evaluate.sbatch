#!/bin/bash
#SBATCH --job-name=reprover-original-evaluate
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=06:00:00
#SBATCH --output=logs/reprover-original-evaluate-%j.out
#SBATCH --error=logs/reprover-original-evaluate-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export ELAN_HOME="${TOOLS_DIR}/elan"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
export INFOVIEW_LEAN_WORKERS=8
export INFOVIEW_SKIP_LEAN_BUILD=1
RUN_DIR="data/intermediate/reprover_original_transition_smoke"

cd "${PROJECT_DIR}"
mkdir -p logs reports

test -x "${PYTHON_ENV}/bin/infoview-data"
test -x lean/.lake/build/bin/incremental_prefix_extract
test "$(wc -l < "${RUN_DIR}/checkpoints.jsonl")" -eq 200
test "$(wc -l < "${RUN_DIR}/beam_proposals.jsonl")" -eq 1000

echo "host=$(hostname)"
echo "workers=${INFOVIEW_LEAN_WORKERS}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" combine-reprover-transition-proposals \
    --checkpoints "${RUN_DIR}/checkpoints.jsonl" \
    --proposals "${RUN_DIR}/beam_proposals.jsonl" \
    --output "${RUN_DIR}/proposals.jsonl" \
    --summary "${RUN_DIR}/proposal_combination.json"

proposal_count="$(wc -l < "${RUN_DIR}/proposals.jsonl")"
if [[ "${proposal_count}" -lt 200 || "${proposal_count}" -gt 1000 ]]; then
    echo "Unexpected deduplicated proposal count: ${proposal_count}" >&2
    exit 1
fi

"${PYTHON_ENV}/bin/infoview-data" evaluate-reprover-transitions \
    --checkpoints "${RUN_DIR}/checkpoints.jsonl" \
    --proposals "${RUN_DIR}/proposals.jsonl" \
    --results "${RUN_DIR}/results.jsonl" \
    --summary "${RUN_DIR}/summary.json" \
    --report reports/reprover_original_transition_smoke_results.md \
    --lean-batch-size 50

test "$(wc -l < "${RUN_DIR}/results.jsonl")" -eq "${proposal_count}"

echo "results=${proposal_count}"
echo "finished=$(date --iso-8601=seconds)"

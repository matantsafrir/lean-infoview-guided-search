#!/bin/bash
#SBATCH --job-name=reprover-original-full-partition
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-original-full-partition-%j.out
#SBATCH --error=logs/reprover-original-full-partition-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export ELAN_HOME="${TOOLS_DIR}/elan"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
RUN_DIR="data/intermediate/reprover_original_transition_full"
PARTS_DIR="${RUN_DIR}/evaluation_parts"

cd "${PROJECT_DIR}"
mkdir -p logs "${RUN_DIR}"

test -f "${RUN_DIR}/checkpoints.jsonl"
test -f "${RUN_DIR}/beam_proposals.jsonl"

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" combine-reprover-transition-proposals \
    --checkpoints "${RUN_DIR}/checkpoints.jsonl" \
    --proposals "${RUN_DIR}/beam_proposals.jsonl" \
    --output "${RUN_DIR}/proposals.jsonl" \
    --summary "${RUN_DIR}/proposal_combination.json"

cd lean
lake build incremental_prefix_extract
cd "${PROJECT_DIR}"

"${PYTHON_ENV}/bin/infoview-data" partition-reprover-evaluation \
    --checkpoints "${RUN_DIR}/checkpoints.jsonl" \
    --proposals "${RUN_DIR}/proposals.jsonl" \
    --output "${PARTS_DIR}" \
    --parts 16 \
    --lean-batch-size 50 \
    --per-batch-overhead 400

echo "combined_proposals=$(wc -l < "${RUN_DIR}/proposals.jsonl")"
echo "finished=$(date --iso-8601=seconds)"

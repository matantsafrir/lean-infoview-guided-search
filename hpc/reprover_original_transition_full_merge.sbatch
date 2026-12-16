#!/bin/bash
#SBATCH --job-name=reprover-original-full-merge
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-original-full-merge-%j.out
#SBATCH --error=logs/reprover-original-full-merge-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export PYTHONUNBUFFERED=1
RUN_DIR="data/intermediate/reprover_original_transition_full"

cd "${PROJECT_DIR}"
mkdir -p logs "${RUN_DIR}" reports

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" merge-reprover-transition-evaluation \
    --checkpoints "${RUN_DIR}/checkpoints.jsonl" \
    --proposals "${RUN_DIR}/proposals.jsonl" \
    --parts "${RUN_DIR}/evaluation_parts" \
    --results "${RUN_DIR}/results.jsonl" \
    --summary "${RUN_DIR}/summary.json" \
    --report reports/reprover_original_transition_full_results.md

echo "results=$(wc -l < "${RUN_DIR}/results.jsonl")"
echo "finished=$(date --iso-8601=seconds)"

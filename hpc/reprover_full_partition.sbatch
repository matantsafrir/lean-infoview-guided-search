#!/bin/bash
#SBATCH --job-name=reprover-full-partition
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-full-partition-%j.out
#SBATCH --error=logs/reprover-full-partition-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

RUN_DIR="data/intermediate/reprover_full_new"
PARTS_DIR="${RUN_DIR}/evaluation_parts"

cd "${PROJECT_DIR}"
mkdir -p logs "${RUN_DIR}"

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

cd lean
lake build incremental_prefix_extract
cd "${PROJECT_DIR}"

"${PYTHON_ENV}/bin/infoview-data" partition-reprover-evaluation \
    --checkpoints "${RUN_DIR}/checkpoints.jsonl" \
    --proposals "${RUN_DIR}/proposals.jsonl" \
    --output "${PARTS_DIR}" \
    --parts 16 \
    --lean-batch-size 50 \
    --per-batch-overhead 200

echo "finished=$(date --iso-8601=seconds)"

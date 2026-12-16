#!/bin/bash
#SBATCH --job-name=qwen-heldout-merge
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/qwen-heldout-merge-%j.out
#SBATCH --error=logs/qwen-heldout-merge-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" merge-qwen-heldout-test \
    --parts 2 \
    --skip-character-similarity

echo "finished=$(date --iso-8601=seconds)"

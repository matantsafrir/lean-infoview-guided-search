#!/bin/bash
#SBATCH --job-name=goal-probe-check
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/goal-probe-full-check-%j.out
#SBATCH --error=logs/goal-probe-full-check-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" \
    validate-active-goal-probe-full-activations

echo "finished=$(date --iso-8601=seconds)"

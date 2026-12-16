#!/bin/bash
#SBATCH --job-name=guided-search-merge
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/guided-search-merge-%j.out
#SBATCH --error=logs/guided-search-merge-%j.err

set -euo pipefail

: "${RUN_NAME:?Set RUN_NAME}"

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
RUN_DIR="data/intermediate/${RUN_NAME}"
REPORT="reports/${RUN_NAME}.md"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports

echo "host=$(hostname)"
echo "run=${RUN_NAME}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.guided_search merge \
    --directory "${RUN_DIR}" \
    --report "${REPORT}"

test -f "${RUN_DIR}/summary.json"
test -f "${RUN_DIR}/searches.jsonl"
test -f "${REPORT}"

echo "finished=$(date --iso-8601=seconds)"

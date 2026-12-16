#!/bin/bash
#SBATCH --job-name=reprover-search-finalize
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=logs/reprover-search-finalize-%j.out
#SBATCH --error=logs/reprover-search-finalize-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports

test -x "${PYTHON_ENV}/bin/python"
test -f data/intermediate/reprover_search_smoke/state.json

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.reprover_search finalize

test -f data/intermediate/reprover_search_smoke/examples.jsonl
test -f data/intermediate/reprover_search_smoke/summary.json
test -f reports/reprover_search_smoke.md

echo "finished=$(date --iso-8601=seconds)"

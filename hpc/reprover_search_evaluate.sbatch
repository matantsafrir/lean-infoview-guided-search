#!/bin/bash
#SBATCH --job-name=reprover-search-evaluate
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=logs/reprover-search-evaluate-%j.out
#SBATCH --error=logs/reprover-search-evaluate-%j.err

set -euo pipefail

: "${ROUND:?Submit with ROUND set to the zero-based search round}"

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export ELAN_HOME="${TOOLS_DIR}/elan"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
export INFOVIEW_LEAN_WORKERS=8
export INFOVIEW_SKIP_LEAN_BUILD=1

cd "${PROJECT_DIR}"
mkdir -p logs

test -x "${PYTHON_ENV}/bin/python"
test -x lean/.lake/build/bin/incremental_prefix_extract
test -f data/intermediate/reprover_search_smoke/state.json

echo "host=$(hostname)"
echo "round=${ROUND}"
echo "workers=${INFOVIEW_LEAN_WORKERS}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.reprover_search evaluate \
    --round "${ROUND}"

test -f "data/intermediate/reprover_search_smoke/rounds/round-$(printf '%02d' "${ROUND}")-results.jsonl"

echo "finished=$(date --iso-8601=seconds)"

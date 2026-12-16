#!/bin/bash
#SBATCH --job-name=reprover-search-prepare
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-search-prepare-%j.out
#SBATCH --error=logs/reprover-search-prepare-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export ELAN_HOME="${TOOLS_DIR}/elan"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports data/intermediate

test -x "${PYTHON_ENV}/bin/python"
test -x "${ELAN_HOME}/bin/lake"
test -f data/intermediate/reprover_full/checkpoints.jsonl
test -f data/processed/final/train.jsonl
test -f data/processed/final/validation.jsonl
test -f data/processed/final/test.jsonl

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -c 'import infoview_data.reprover_search'
cd "${PROJECT_DIR}/lean"
lake build incremental_prefix_extract
cd "${PROJECT_DIR}"

"${PYTHON_ENV}/bin/python" -m infoview_data.reprover_search prepare \
    --theorem-count 200 \
    --candidates 5 \
    --max-expansions 8

test -f data/intermediate/reprover_search_smoke/state.json
test -f data/intermediate/reprover_search_smoke/theorems.jsonl
test "$(wc -l < data/intermediate/reprover_search_smoke/theorems.jsonl)" -eq 200

echo "finished=$(date --iso-8601=seconds)"

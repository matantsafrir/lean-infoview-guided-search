#!/bin/bash
#SBATCH --job-name=reprover-original-prepare
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/reprover-original-prepare-%j.out
#SBATCH --error=logs/reprover-original-prepare-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export ELAN_HOME="${TOOLS_DIR}/elan"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
RUN_DIR="data/intermediate/reprover_original_transition_smoke"

cd "${PROJECT_DIR}"
mkdir -p logs reports "${RUN_DIR}"

test -x "${PYTHON_ENV}/bin/python"
test -x "${ELAN_HOME}/bin/lake"
test -f manifests/elementary_discrete_math.json
test -f data/intermediate/positive_dataset_split/assignments.jsonl
test -d data/shards/mathlib_positive

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -c 'import infoview_data.original_transition'
cd "${PROJECT_DIR}/lean"
lake build incremental_prefix_extract
cd "${PROJECT_DIR}"

"${PYTHON_ENV}/bin/python" -m infoview_data.original_transition prepare \
    --manifest manifests/elementary_discrete_math.json \
    --input data/shards/mathlib_positive \
    --assignments data/intermediate/positive_dataset_split/assignments.jsonl \
    --directory "${RUN_DIR}" \
    --count 200

test "$(wc -l < "${RUN_DIR}/checkpoints.jsonl")" -eq 200

echo "checkpoints=200"
echo "finished=$(date --iso-8601=seconds)"

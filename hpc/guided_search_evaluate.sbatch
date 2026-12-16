#!/bin/bash
#SBATCH --job-name=guided-search-evaluate
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=logs/guided-search-evaluate-%A_%a.out
#SBATCH --error=logs/guided-search-evaluate-%A_%a.err

set -euo pipefail

: "${RUN_NAME:?Set RUN_NAME}"
: "${ROUND:?Set zero-based ROUND}"

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
RUN_DIR="data/intermediate/${RUN_NAME}"
export ELAN_HOME="${TOOLS_DIR}/elan"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
export INFOVIEW_LEAN_WORKERS=8
export INFOVIEW_SKIP_LEAN_BUILD=1

cd "${PROJECT_DIR}"
mkdir -p logs

test -x lean/.lake/build/bin/incremental_prefix_extract
test -f "${RUN_DIR}/parts/part-$(printf '%02d' "${SLURM_ARRAY_TASK_ID}")/state.json"

echo "host=$(hostname)"
echo "run=${RUN_NAME}"
echo "part=${SLURM_ARRAY_TASK_ID}"
echo "round=${ROUND}"
echo "workers=${INFOVIEW_LEAN_WORKERS}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.guided_search evaluate \
    --directory "${RUN_DIR}" \
    --part "${SLURM_ARRAY_TASK_ID}" \
    --round "${ROUND}"

echo "finished=$(date --iso-8601=seconds)"

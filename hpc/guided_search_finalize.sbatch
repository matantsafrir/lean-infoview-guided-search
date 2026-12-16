#!/bin/bash
#SBATCH --job-name=guided-search-finalize
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=logs/guided-search-finalize-%A_%a.out
#SBATCH --error=logs/guided-search-finalize-%A_%a.err

set -euo pipefail

: "${RUN_NAME:?Set RUN_NAME}"

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
RUN_DIR="data/intermediate/${RUN_NAME}"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs

echo "host=$(hostname)"
echo "run=${RUN_NAME}"
echo "part=${SLURM_ARRAY_TASK_ID}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.guided_search finalize \
    --directory "${RUN_DIR}" \
    --part "${SLURM_ARRAY_TASK_ID}"

echo "finished=$(date --iso-8601=seconds)"

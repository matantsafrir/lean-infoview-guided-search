#!/bin/bash
#SBATCH --job-name=lean-infoview-array
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=1-00:00:00
#SBATCH --array=0-15%8
#SBATCH --output=logs/extract-array-%A_%a.out
#SBATCH --error=logs/extract-array-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

PART_INDEX="$(printf '%02d' "${SLURM_ARRAY_TASK_ID}")"
PART_MANIFEST="hpc/generated_manifests/part-${PART_INDEX}.json"
OUTPUT_ROOT="data/shards/mathlib_positive"
RUN_SUMMARY="${OUTPUT_ROOT}/run_summaries/part-${PART_INDEX}.json"

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f "${PROJECT_DIR}/${PART_MANIFEST}" ]]; then
    echo "Missing generated part manifest: ${PART_MANIFEST}" >&2
    exit 1
fi

cd "${PROJECT_DIR}"
echo "host=$(hostname)"
echo "array_job=${SLURM_ARRAY_JOB_ID}"
echo "array_task=${SLURM_ARRAY_TASK_ID}"
echo "manifest=${PART_MANIFEST}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" build-mathlib-shards \
    --manifest "${PART_MANIFEST}" \
    --output "${OUTPUT_ROOT}" \
    --run-summary "${RUN_SUMMARY}"

echo "finished=$(date --iso-8601=seconds)"

#!/bin/bash
#SBATCH --job-name=lean-infoview-extract
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=1-00:00:00
#SBATCH --output=logs/extract-%j.out
#SBATCH --error=logs/extract-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

INFOVIEW_MANIFEST="${INFOVIEW_MANIFEST:-manifests/elementary_discrete_math.json}"
INFOVIEW_OUTPUT="${INFOVIEW_OUTPUT:-data/shards/mathlib_positive}"

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi

cd "${PROJECT_DIR}"
echo "host=$(hostname)"
echo "manifest=${INFOVIEW_MANIFEST}"
echo "output=${INFOVIEW_OUTPUT}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" build-mathlib-shards \
    --manifest "${INFOVIEW_MANIFEST}" \
    --output "${INFOVIEW_OUTPUT}"

echo "finished=$(date --iso-8601=seconds)"

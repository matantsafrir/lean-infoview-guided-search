#!/bin/bash
#SBATCH --job-name=lean-infoview-validate
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/validate-%j.out
#SBATCH --error=logs/validate-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"

cd "${PROJECT_DIR}"
echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" validate-mathlib-shards \
    --manifest manifests/elementary_discrete_math.json \
    --inventory data/intermediate/manifest_inventory/inventory.json \
    --output data/shards/mathlib_positive

echo "finished=$(date --iso-8601=seconds)"

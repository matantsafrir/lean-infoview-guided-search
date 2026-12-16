#!/bin/bash
#SBATCH --job-name=reprover-evaluate
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=06:00:00
#SBATCH --output=logs/reprover-evaluate-%j.out
#SBATCH --error=logs/reprover-evaluate-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1
export INFOVIEW_LEAN_WORKERS=8

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f "${PROJECT_DIR}/data/intermediate/reprover_compatibility_pilot/proposals.jsonl" ]]; then
    echo "Missing saved ReProver proposals" >&2
    exit 1
fi

cd "${PROJECT_DIR}"
mkdir -p logs

echo "host=$(hostname)"
echo "workers=${INFOVIEW_LEAN_WORKERS}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" evaluate-reprover-pilot \
    --lean-batch-size 10

echo "finished=$(date --iso-8601=seconds)"

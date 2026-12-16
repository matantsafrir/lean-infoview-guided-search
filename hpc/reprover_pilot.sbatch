#!/bin/bash
#SBATCH --job-name=reprover-pilot
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --time=02:00:00
#SBATCH --output=logs/reprover-pilot-%j.out
#SBATCH --error=logs/reprover-pilot-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
export HF_HOME="${TOOLS_DIR}/huggingface"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}"

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "started=$(date --iso-8601=seconds)"

# The positive-data environment intentionally has no ML dependencies. Install
# the small, optional ReProver stack into the existing project environment.
"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[dev,reprover]"

"${PYTHON_ENV}/bin/infoview-data" prepare-reprover-pilot \
    --manifest manifests/elementary_discrete_math.json

"${PYTHON_ENV}/bin/infoview-data" generate-reprover-pilot \
    --device cuda \
    --batch-size 8

"${PYTHON_ENV}/bin/infoview-data" evaluate-reprover-pilot \
    --lean-batch-size 20

echo "finished=$(date --iso-8601=seconds)"

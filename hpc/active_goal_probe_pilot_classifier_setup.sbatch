#!/bin/bash
#SBATCH --job-name=goal-probe-setup
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=logs/goal-probe-setup-%j.out
#SBATCH --error=logs/goal-probe-setup-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[probe]"
"${PYTHON_ENV}/bin/python" -c \
    'import numpy, sklearn; print("numpy", numpy.__version__, "sklearn", sklearn.__version__)'

echo "finished=$(date --iso-8601=seconds)"

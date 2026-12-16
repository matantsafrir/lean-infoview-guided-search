#!/bin/bash
#SBATCH --job-name=guided-search-setup
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=logs/guided-search-setup-%j.out
#SBATCH --error=logs/guided-search-setup-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[probe,reprover]"
"${PYTHON_ENV}/bin/python" -c \
    'import numpy, sklearn, sentencepiece, torch, transformers; print("guided-search dependencies found")'
"${PYTHON_ENV}/bin/python" -m py_compile \
    src/infoview_data/guided_search.py

echo "finished=$(date --iso-8601=seconds)"

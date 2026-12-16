#!/bin/bash
#SBATCH --job-name=transition-probe-plan
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=cpu_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --time=01:00:00
#SBATCH --output=logs/transition-probe-plan-%j.out
#SBATCH --error=logs/transition-probe-plan-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export HF_HOME="${SCRATCH}/lean-infoview-tools/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs reports data/intermediate/transition_outcome_probe/manifests

test -f data/intermediate/reprover_original_transition_full/results.jsonl

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m infoview_data.transition_outcome_probe prepare

wc -l data/intermediate/transition_outcome_probe/manifests/*_manifest.jsonl
echo "finished=$(date --iso-8601=seconds)"

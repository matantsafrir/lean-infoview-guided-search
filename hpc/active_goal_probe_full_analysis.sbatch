#!/bin/bash
#SBATCH --job-name=goal-probe-analysis
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/goal-probe-analysis-%j.out
#SBATCH --error=logs/goal-probe-analysis-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK}"
export MKL_NUM_THREADS="${SLURM_CPUS_PER_TASK}"
export OPENBLAS_NUM_THREADS="${SLURM_CPUS_PER_TASK}"

cd "${PROJECT_DIR}"
mkdir -p logs reports

test -f data/intermediate/active_goal_probe/probes/full/comparison.json
test -f data/intermediate/active_goal_probe/test_manifest.jsonl

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}" --no-deps

"${PYTHON_ENV}/bin/infoview-data" analyze-active-goal-probe-full \
    --bootstrap-repetitions 2000 \
    --seed 314159

echo "finished=$(date --iso-8601=seconds)"

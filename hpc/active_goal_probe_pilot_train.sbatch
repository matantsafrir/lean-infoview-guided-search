#!/bin/bash
#SBATCH --job-name=goal-probe-train
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --array=0-1%2
#SBATCH --output=logs/goal-probe-train-%A_%a.out
#SBATCH --error=logs/goal-probe-train-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK}"
export MKL_NUM_THREADS="${SLURM_CPUS_PER_TASK}"

cd "${PROJECT_DIR}"
mkdir -p logs data/intermediate/active_goal_probe/probes/pilot

case "${SLURM_ARRAY_TASK_ID}" in
    0) model_key="base" ;;
    1) model_key="sft" ;;
    *)
        echo "Unexpected array task ${SLURM_ARRAY_TASK_ID}" >&2
        exit 1
        ;;
esac

activations="data/intermediate/active_goal_probe/activations/pilot/${model_key}"
output="data/intermediate/active_goal_probe/probes/pilot/${model_key}"

test -f "${activations}/validation/state.json"
test -f "${activations}/test/state.json"

echo "host=$(hostname)"
echo "array_job=${SLURM_ARRAY_JOB_ID}"
echo "array_task=${SLURM_ARRAY_TASK_ID}"
echo "model_key=${model_key}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" train-active-goal-probe-pilot \
    --activations "${activations}" \
    --output "${output}" \
    --model-key "${model_key}" \
    --layers 0 1 9 18 27 36 \
    --regularization-grid 0.0001 0.001 0.01 0.1 1 10 \
    --seed 1729 \
    --max-iterations 5000 \
    --random-control-repeats 20

echo "finished=$(date --iso-8601=seconds)"

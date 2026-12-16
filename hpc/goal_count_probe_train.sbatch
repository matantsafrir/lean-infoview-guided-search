#!/bin/bash
#SBATCH --job-name=goal-count-layer
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=06:00:00
#SBATCH --array=0-73%12
#SBATCH --output=logs/goal-count-layer-%A_%a.out
#SBATCH --error=logs/goal-count-layer-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK}"
export MKL_NUM_THREADS="${SLURM_CPUS_PER_TASK}"
export OPENBLAS_NUM_THREADS="${SLURM_CPUS_PER_TASK}"

cd "${PROJECT_DIR}"
mkdir -p logs data/intermediate/goal_count_probe/probes/full

task="${SLURM_ARRAY_TASK_ID}"
if (( task < 37 )); then
    model_key="base"
    layer="${task}"
else
    model_key="sft"
    layer="$((task - 37))"
fi

layer_name="$(printf 'layer-%02d' "${layer}")"
activations="data/intermediate/active_goal_probe/activations/full/${model_key}"
manifests="data/intermediate/goal_count_probe"
output="data/intermediate/goal_count_probe/probes/full/${model_key}/${layer_name}"

test -f "${activations}/validation/state.json"
test -f "${activations}/test/state.json"
test -f "${manifests}/validation_manifest.jsonl"
test -f "${manifests}/test_manifest.jsonl"
test -f "${manifests}/matched_test_manifest.jsonl"

echo "host=$(hostname)"
echo "array_job=${SLURM_ARRAY_JOB_ID}"
echo "array_task=${SLURM_ARRAY_TASK_ID}"
echo "model_key=${model_key}"
echo "layer=${layer}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" train-goal-count-probe-layer \
    --activations "${activations}" \
    --manifests "${manifests}" \
    --output "${output}" \
    --model-key "${model_key}" \
    --layer "${layer}" \
    --regularization-grid 0.0001 0.001 0.01 0.1 1 10 \
    --seed 1729 \
    --max-iterations 2000 \
    --random-control-repeats 20

echo "finished=$(date --iso-8601=seconds)"

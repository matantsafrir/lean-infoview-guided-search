#!/bin/bash
#SBATCH --job-name=goal-probe-pilot
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --gres=gpu:1
#SBATCH --time=04:00:00
#SBATCH --array=0-1%2
#SBATCH --output=logs/goal-probe-pilot-%A_%a.out
#SBATCH --error=logs/goal-probe-pilot-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
export HF_HOME="${TOOLS_DIR}/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" \
    data/intermediate/active_goal_probe/activations/pilot

test -x "${PYTHON_ENV}/bin/infoview-data"
test -f data/intermediate/active_goal_probe/pilot_validation_manifest.jsonl
test -f data/intermediate/active_goal_probe/pilot_test_manifest.jsonl

case "${SLURM_ARRAY_TASK_ID}" in
    0)
        model_key="base"
        model="Qwen/Qwen2.5-Coder-3B"
        ;;
    1)
        model_key="sft"
        model="artifacts/qwen_sft_full/final"
        test -f "${model}/model.safetensors"
        ;;
    *)
        echo "Unexpected array task ${SLURM_ARRAY_TASK_ID}" >&2
        exit 1
        ;;
esac

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "array_job=${SLURM_ARRAY_JOB_ID}"
echo "array_task=${SLURM_ARRAY_TASK_ID}"
echo "model_key=${model_key}"
echo "model=${model}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}" --no-deps
"${PYTHON_ENV}/bin/python" -c 'import numpy, torch, transformers'

for split in validation test; do
    manifest="data/intermediate/active_goal_probe/pilot_${split}_manifest.jsonl"
    output="data/intermediate/active_goal_probe/activations/pilot/${model_key}/${split}"
    count="$(wc -l < "${manifest}")"
    if [[ "${count}" -ne 2000 ]]; then
        echo "Expected 2000 ${split} pilot examples, found ${count}" >&2
        exit 1
    fi
    "${PYTHON_ENV}/bin/infoview-data" \
        extract-active-goal-probe-activations \
        --manifest "${manifest}" \
        --output "${output}" \
        --model "${model}" \
        --model-key "${model_key}" \
        --batch-size 16 \
        --shard-size 256
done

echo "finished=$(date --iso-8601=seconds)"

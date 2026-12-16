#!/bin/bash
#SBATCH --job-name=transition-probe-extract
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --gres=gpu:1
#SBATCH --time=12:00:00
#SBATCH --array=0-1%2
#SBATCH --output=logs/transition-probe-extract-%A_%a.out
#SBATCH --error=logs/transition-probe-extract-%A_%a.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export HF_HOME="${SCRATCH}/lean-infoview-tools/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs data/intermediate/transition_outcome_probe/activations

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
echo "model_key=${model_key}"
echo "started=$(date --iso-8601=seconds)"

for split in train validation test; do
    manifest="data/intermediate/transition_outcome_probe/manifests/${split}_manifest.jsonl"
    output="data/intermediate/transition_outcome_probe/activations/${model_key}/${split}"
    test -f "${manifest}"
    echo "${split}_examples=$(wc -l < "${manifest}")"
    "${PYTHON_ENV}/bin/python" -m infoview_data.transition_outcome_probe extract \
        --manifest "${manifest}" \
        --output "${output}" \
        --model "${model}" \
        --model-key "${model_key}" \
        --batch-size 8 \
        --shard-size 256
done

echo "finished=$(date --iso-8601=seconds)"

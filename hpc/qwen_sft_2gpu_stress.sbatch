#!/bin/bash
#SBATCH --job-name=qwen-sft-2gpu-test
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --gres=gpu:2
#SBATCH --time=02:00:00
#SBATCH --output=logs/qwen-sft-2gpu-test-%j.out
#SBATCH --error=logs/qwen-sft-2gpu-test-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export HF_HOME="${TOOLS_DIR}/huggingface"
PYTHON_ENV="${TOOLS_DIR}/python"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" artifacts/qwen_sft_2gpu_stress

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f data/intermediate/qwen_sft_4gpu_stress/train.jsonl ]]; then
    echo "Missing frozen long-sequence stress sample" >&2
    exit 1
fi

train_count="$(wc -l < data/intermediate/qwen_sft_4gpu_stress/train.jsonl)"
if [[ "${train_count}" -ne 20 ]]; then
    echo "Expected 20 stress-test examples, found ${train_count}" >&2
    exit 1
fi

echo "host=$(hostname)"
echo "gpus=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "train_count=${train_count}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[sft]"
"${PYTHON_ENV}/bin/python" -m infoview_data.sft --preflight-only

if [[ ! -f artifacts/qwen_sft_2gpu_stress/training_summary.json ]]; then
    "${PYTHON_ENV}/bin/torchrun" \
        --standalone \
        --nproc_per_node=2 \
        -m infoview_data.sft \
        --train data/intermediate/qwen_sft_4gpu_stress/train.jsonl \
        --model Qwen/Qwen2.5-Coder-3B \
        --output artifacts/qwen_sft_2gpu_stress \
        --max-steps 4 \
        --max-sequence-length 8192 \
        --gradient-accumulation-steps 8 \
        --learning-rate 2e-5 \
        --expected-world-size 2 \
        --purpose two_gpu_long_sequence_stress_test
else
    echo "Training summary already exists; preserving completed stress test"
fi

test -f artifacts/qwen_sft_2gpu_stress/training_summary.json
echo "Two-GPU long-sequence stress test complete"
echo "finished=$(date --iso-8601=seconds)"

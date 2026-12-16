#!/bin/bash
#SBATCH --job-name=qwen-baseline
#SBATCH --account=torch_pr_40_general
#SBATCH --partition=l40s_public
#SBATCH --qos=gpu48
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --time=04:00:00
#SBATCH --output=logs/qwen-baseline-%j.out
#SBATCH --error=logs/qwen-baseline-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export HF_HOME="${TOOLS_DIR}/huggingface"
PYTHON_ENV="${TOOLS_DIR}/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs "${HF_HOME}" data/intermediate/qwen_pretrained_baseline reports

if [[ ! -x "${PYTHON_ENV}/bin/infoview-data" ]]; then
    echo "Missing HPC environment; run hpc/setup_torch.sbatch first" >&2
    exit 1
fi
if [[ ! -f data/intermediate/qwen_pretrained_baseline/sample.jsonl ]]; then
    echo "Missing frozen baseline sample" >&2
    exit 1
fi

sample_count="$(wc -l < data/intermediate/qwen_pretrained_baseline/sample.jsonl)"
if [[ "${sample_count}" -ne 200 ]]; then
    echo "Expected 200 baseline examples, found ${sample_count}" >&2
    exit 1
fi

echo "host=$(hostname)"
echo "gpu=${CUDA_VISIBLE_DEVICES:-not-assigned}"
echo "sample_count=${sample_count}"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[baseline]"

"${PYTHON_ENV}/bin/infoview-data" generate-qwen-baseline \
    --model Qwen/Qwen2.5-Coder-3B \
    --batch-size 4 \
    --max-new-tokens 1024

"${PYTHON_ENV}/bin/infoview-data" evaluate-qwen-baseline

echo "finished=$(date --iso-8601=seconds)"

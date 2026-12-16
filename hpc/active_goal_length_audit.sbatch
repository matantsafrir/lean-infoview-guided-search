#!/bin/bash
#SBATCH --job-name=goal-length-audit
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/goal-length-audit-%j.out
#SBATCH --error=logs/goal-length-audit-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export HF_HOME="${SCRATCH}/lean-infoview-tools/huggingface"
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false

cd "${PROJECT_DIR}"
mkdir -p logs reports data/intermediate/active_goal_length_audit

test -x "${PYTHON_ENV}/bin/infoview-data"
test -f data/processed/final/train.jsonl
test -f data/processed/final/validation.jsonl
test -f data/processed/final/test.jsonl
test -f data/intermediate/final_dataset/train.index.jsonl
test -f data/intermediate/final_dataset/validation.index.jsonl
test -f data/intermediate/final_dataset/test.index.jsonl

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" audit-active-goal-length \
    --model Qwen/Qwen2.5-Coder-3B \
    --bins 10 \
    --batch-size 512

echo "finished=$(date --iso-8601=seconds)"

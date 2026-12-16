#!/bin/bash
#SBATCH --job-name=qwen-base-merge
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/qwen-base-heldout-merge-%j.out
#SBATCH --error=logs/qwen-base-heldout-merge-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
SOURCE_DIRECTORY="data/intermediate/qwen_sft_heldout_test"
OUTPUT_DIRECTORY="data/intermediate/qwen_base_heldout_test"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports "${OUTPUT_DIRECTORY}"

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" merge-qwen-heldout-test \
    --sample "${SOURCE_DIRECTORY}/sample.jsonl" \
    --shards "${SOURCE_DIRECTORY}/shards" \
    --prediction-parts "${OUTPUT_DIRECTORY}/prediction_parts" \
    --output "${OUTPUT_DIRECTORY}/predictions.jsonl" \
    --summary "${OUTPUT_DIRECTORY}/summary.json" \
    --report reports/qwen_base_heldout_test.md \
    --parts 2 \
    --skip-character-similarity

echo "finished=$(date --iso-8601=seconds)"

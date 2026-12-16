#!/bin/bash
#SBATCH --job-name=guided-search-prepare
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=logs/guided-search-prepare-%j.out
#SBATCH --error=logs/guided-search-prepare-%j.err

set -euo pipefail

: "${RUN_NAME:?Set RUN_NAME}"
: "${SEARCH_SPLIT:?Set SEARCH_SPLIT}"
: "${THEOREM_COUNT:?Set THEOREM_COUNT to a number or all}"
: "${PART_COUNT:?Set PART_COUNT}"
: "${LEAN_CALL_BUDGET:?Set LEAN_CALL_BUDGET}"
: "${MAX_ROUNDS:?Set MAX_ROUNDS}"
: "${REPORTED_BUDGETS:?Set colon-separated REPORTED_BUDGETS}"
INCLUDE_PRUNING_POLICY="${INCLUDE_PRUNING_POLICY:-0}"

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"
RUN_DIR="data/intermediate/${RUN_NAME}"
export ELAN_HOME="${TOOLS_DIR}/elan"
export PATH="${ELAN_HOME}/bin:${PATH}"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports data/intermediate

test -x "${PYTHON_ENV}/bin/python"
test -f data/intermediate/reprover_original_transition_full/checkpoints.jsonl
test -f data/intermediate/transition_outcome_probe/probes/sft/layer-00/results.json
test -f artifacts/qwen_sft_full/final/model.safetensors
if [[ -e "${RUN_DIR}/preparation.json" ]]; then
    echo "A guided-search run already exists at ${RUN_DIR}; preserving it." >&2
    exit 1
fi

echo "host=$(hostname)"
echo "run=${RUN_NAME}"
echo "split=${SEARCH_SPLIT}"
echo "started=$(date --iso-8601=seconds)"

cd "${PROJECT_DIR}/lean"
lake build incremental_prefix_extract
cd "${PROJECT_DIR}"

IFS=: read -r -a budget_values <<< "${REPORTED_BUDGETS}"
arguments=(
    prepare
    --directory "${RUN_DIR}"
    --split "${SEARCH_SPLIT}"
    --parts "${PART_COUNT}"
    --candidates 5
    --lean-call-budget "${LEAN_CALL_BUDGET}"
    --max-rounds "${MAX_ROUNDS}"
    --budgets "${budget_values[@]}"
)
if [[ "${THEOREM_COUNT}" != "all" ]]; then
    arguments+=(--count "${THEOREM_COUNT}")
fi
if [[ "${INCLUDE_PRUNING_POLICY}" == "1" ]]; then
    arguments+=(--include-pruning-policy)
fi

"${PYTHON_ENV}/bin/python" -m infoview_data.guided_search "${arguments[@]}"

test -f "${RUN_DIR}/preparation.json"
test "$(find "${RUN_DIR}/parts" -mindepth 1 -maxdepth 1 -type d | wc -l)" \
    -eq "${PART_COUNT}"

echo "finished=$(date --iso-8601=seconds)"

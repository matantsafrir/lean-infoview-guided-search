#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
RUN_NAME="guided_reprover_search_pruning_smoke"
RUN_DIR="${PROJECT_DIR}/data/intermediate/${RUN_NAME}"
PART_COUNT=2
MAX_ROUNDS=12

cd "${PROJECT_DIR}"
mkdir -p logs

test -f data/intermediate/reprover_original_transition_full/checkpoints.jsonl
test -f data/intermediate/transition_outcome_probe/probes/sft/layer-00/results.json
test -f artifacts/qwen_sft_full/final/model.safetensors
if [[ -e "${RUN_DIR}/preparation.json" ]]; then
    echo "A pruning smoke test already exists at ${RUN_DIR}. It is being preserved." >&2
    exit 1
fi

setup_result="$(sbatch --parsable hpc/guided_search_setup.sbatch)"
setup_job="${setup_result%%;*}"
prepare_result="$(
    sbatch --parsable \
        --dependency="afterok:${setup_job}" \
        --export="ALL,RUN_NAME=${RUN_NAME},SEARCH_SPLIT=validation,THEOREM_COUNT=40,PART_COUNT=${PART_COUNT},LEAN_CALL_BUDGET=25,MAX_ROUNDS=${MAX_ROUNDS},REPORTED_BUDGETS=5:10:25,INCLUDE_PRUNING_POLICY=1" \
        hpc/guided_search_prepare.sbatch
)"
prepare_job="${prepare_result%%;*}"
previous_job="${prepare_job}"
all_jobs="${setup_job},${prepare_job}"

echo "Environment setup: ${setup_job}"
echo "Pruning smoke-test preparation: ${prepare_job}"
for ((round=0; round<MAX_ROUNDS; round++)); do
    generation_result="$(
        sbatch --parsable \
            --array="0-$((PART_COUNT - 1))%2" \
            --dependency="afterok:${previous_job}" \
            --export="ALL,RUN_NAME=${RUN_NAME},ROUND=${round}" \
            hpc/guided_search_generate.sbatch
    )"
    generation_job="${generation_result%%;*}"
    evaluation_result="$(
        sbatch --parsable \
            --array="0-$((PART_COUNT - 1))%2" \
            --dependency="afterok:${generation_job}" \
            --export="ALL,RUN_NAME=${RUN_NAME},ROUND=${round}" \
            hpc/guided_search_evaluate.sbatch
    )"
    evaluation_job="${evaluation_result%%;*}"
    previous_job="${evaluation_job}"
    all_jobs="${all_jobs},${generation_job},${evaluation_job}"
    echo "Round ${round}: generation=${generation_job}, evaluation=${evaluation_job}"
done

finalize_result="$(
    sbatch --parsable \
        --array="0-$((PART_COUNT - 1))%2" \
        --dependency="afterok:${previous_job}" \
        --export="ALL,RUN_NAME=${RUN_NAME}" \
        hpc/guided_search_finalize.sbatch
)"
finalize_job="${finalize_result%%;*}"
merge_result="$(
    sbatch --parsable \
        --dependency="afterok:${finalize_job}" \
        --export="ALL,RUN_NAME=${RUN_NAME}" \
        hpc/guided_search_merge.sbatch
)"
merge_job="${merge_result%%;*}"
all_jobs="${all_jobs},${finalize_job},${merge_job}"

echo "Part finalization: ${finalize_job}"
echo "Merge and report: ${merge_job}"
echo "Monitor with: squeue -j ${all_jobs}"
echo "Scientific status:"
echo "  cd ${PROJECT_DIR}"
echo "  ${SCRATCH}/lean-infoview-tools/python/bin/python -m infoview_data.guided_search status --directory data/intermediate/${RUN_NAME}"

#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
RUN_DIR="${PROJECT_DIR}/data/intermediate/reprover_transition_pilot"

cd "${PROJECT_DIR}"
mkdir -p logs

for required in \
    "${RUN_DIR}/checkpoints.jsonl" \
    "${RUN_DIR}/checkpoints_train.jsonl" \
    "${RUN_DIR}/checkpoints_heldout.jsonl" \
    "${RUN_DIR}/beam_proposals.jsonl"; do
    if [[ ! -f "${required}" ]]; then
        echo "Missing required transition artifact: ${required}" >&2
        exit 1
    fi
done

if [[ "$(wc -l < "${RUN_DIR}/checkpoints.jsonl")" -ne 4005 ]]; then
    echo "Expected 4005 clean post-by checkpoints" >&2
    exit 1
fi
if [[ "$(wc -l < "${RUN_DIR}/beam_proposals.jsonl")" -ne 20025 ]]; then
    echo "Expected 20025 saved beam proposals" >&2
    exit 1
fi

generation_result="$(sbatch --parsable hpc/reprover_transition_generate.sbatch)"
generation_job="${generation_result%%;*}"
partition_result="$(
    sbatch --parsable \
        --dependency="afterok:${generation_job}" \
        hpc/reprover_transition_partition.sbatch
)"
partition_job="${partition_result%%;*}"
evaluation_result="$(
    sbatch --parsable \
        --dependency="afterok:${partition_job}" \
        hpc/reprover_transition_evaluate_array.sbatch
)"
evaluation_job="${evaluation_result%%;*}"
merge_result="$(
    sbatch --parsable \
        --dependency="afterok:${evaluation_job}" \
        hpc/reprover_transition_merge.sbatch
)"
merge_job="${merge_result%%;*}"

echo "Sampled generation array submitted: ${generation_job}"
echo "Combination and partition submitted: ${partition_job}"
echo "Same-path Lean evaluation array submitted: ${evaluation_job}"
echo "Merge and report submitted: ${merge_job}"
echo "Monitor with: squeue -j ${generation_job},${partition_job},${evaluation_job},${merge_job}"

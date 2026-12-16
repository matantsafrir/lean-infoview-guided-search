#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
FULL_DIR="${PROJECT_DIR}/data/intermediate/reprover_full"
NEW_DIR="${PROJECT_DIR}/data/intermediate/reprover_full_new"
OLD_DIR="${PROJECT_DIR}/data/intermediate/reprover_scale_check"

cd "${PROJECT_DIR}"
mkdir -p logs

for required in \
    "${FULL_DIR}/checkpoints.jsonl" \
    "${NEW_DIR}/checkpoints.jsonl" \
    "${OLD_DIR}/checkpoints.jsonl" \
    "${OLD_DIR}/proposals.jsonl" \
    "${OLD_DIR}/results.jsonl"; do
    if [[ ! -f "${required}" ]]; then
        echo "Missing required artifact: ${required}" >&2
        exit 1
    fi
done

if [[ "$(wc -l < "${FULL_DIR}/checkpoints.jsonl")" -ne 8588 ]]; then
    echo "The full checkpoint file does not contain 8588 records" >&2
    exit 1
fi
if [[ "$(wc -l < "${NEW_DIR}/checkpoints.jsonl")" -ne 7588 ]]; then
    echo "The new checkpoint file does not contain 7588 records" >&2
    exit 1
fi
if [[ "$(wc -l < "${OLD_DIR}/results.jsonl")" -ne 5000 ]]; then
    echo "The completed scale-check run does not contain 5000 results" >&2
    exit 1
fi

generation_result="$(sbatch --parsable hpc/reprover_full_generate.sbatch)"
generation_job="${generation_result%%;*}"
partition_result="$(
    sbatch --parsable \
        --dependency="afterok:${generation_job}" \
        hpc/reprover_full_partition.sbatch
)"
partition_job="${partition_result%%;*}"
evaluation_result="$(
    sbatch --parsable \
        --dependency="afterok:${partition_job}" \
        hpc/reprover_full_evaluate_array.sbatch
)"
evaluation_job="${evaluation_result%%;*}"
merge_result="$(
    sbatch --parsable \
        --dependency="afterok:${evaluation_job}" \
        hpc/reprover_full_merge.sbatch
)"
merge_job="${merge_result%%;*}"

echo "Generation job submitted: ${generation_job}"
echo "Partition job submitted: ${partition_job}"
echo "Evaluation array submitted: ${evaluation_job}"
echo "Merge and validation job submitted: ${merge_job}"
echo "Monitor with: squeue -j ${generation_job},${partition_job},${evaluation_job},${merge_job}"

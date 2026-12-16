#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
RUN_DIR="${PROJECT_DIR}/data/intermediate/reprover_original_transition_full"

cd "${PROJECT_DIR}"
mkdir -p logs

if [[ -e "${RUN_DIR}/checkpoints.jsonl" ]]; then
    echo "A frozen full sample already exists at ${RUN_DIR}/checkpoints.jsonl." >&2
    echo "It is being preserved; resume its failed stage rather than replacing it." >&2
    exit 1
fi

prepare_result="$(sbatch --parsable hpc/reprover_original_transition_full_prepare.sbatch)"
prepare_job="${prepare_result%%;*}"
generation_result="$(
    sbatch --parsable \
        --dependency="afterok:${prepare_job}" \
        hpc/reprover_original_transition_full_generate.sbatch
)"
generation_job="${generation_result%%;*}"
partition_result="$(
    sbatch --parsable \
        --dependency="afterok:${generation_job}" \
        hpc/reprover_original_transition_full_partition.sbatch
)"
partition_job="${partition_result%%;*}"
evaluation_result="$(
    sbatch --parsable \
        --dependency="afterok:${partition_job}" \
        hpc/reprover_original_transition_full_evaluate_array.sbatch
)"
evaluation_job="${evaluation_result%%;*}"
merge_result="$(
    sbatch --parsable \
        --dependency="afterok:${evaluation_job}" \
        hpc/reprover_original_transition_full_merge.sbatch
)"
merge_job="${merge_result%%;*}"

echo "Full original-location preparation submitted: ${prepare_job}"
echo "Five-candidate ReProver generation submitted: ${generation_job}"
echo "Combination and partition submitted: ${partition_job}"
echo "Parallel Lean transition evaluation submitted: ${evaluation_job}"
echo "Merge and validation submitted: ${merge_job}"
echo "Monitor with: squeue -j ${prepare_job},${generation_job},${partition_job},${evaluation_job},${merge_job}"

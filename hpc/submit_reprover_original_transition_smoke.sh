#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
RUN_DIR="${PROJECT_DIR}/data/intermediate/reprover_original_transition_smoke"

cd "${PROJECT_DIR}"
mkdir -p logs

if [[ -e "${RUN_DIR}/checkpoints.jsonl" ]]; then
    echo "A frozen smoke sample already exists at ${RUN_DIR}/checkpoints.jsonl." >&2
    echo "It is being preserved; do not silently replace selected proof locations." >&2
    exit 1
fi

prepare_result="$(sbatch --parsable hpc/reprover_original_transition_prepare.sbatch)"
prepare_job="${prepare_result%%;*}"
generation_result="$(
    sbatch --parsable \
        --dependency="afterok:${prepare_job}" \
        hpc/reprover_original_transition_generate.sbatch
)"
generation_job="${generation_result%%;*}"
evaluation_result="$(
    sbatch --parsable \
        --dependency="afterok:${generation_job}" \
        hpc/reprover_original_transition_evaluate.sbatch
)"
evaluation_job="${evaluation_result%%;*}"

echo "Original-location preparation submitted: ${prepare_job}"
echo "Five-candidate ReProver generation submitted: ${generation_job}"
echo "Dependent Lean transition evaluation submitted: ${evaluation_job}"
echo "Monitor with: squeue -j ${prepare_job},${generation_job},${evaluation_job}"

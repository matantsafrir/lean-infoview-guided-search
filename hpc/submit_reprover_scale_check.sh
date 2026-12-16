#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
CHECKPOINTS="${PROJECT_DIR}/data/intermediate/reprover_scale_check/checkpoints.jsonl"

cd "${PROJECT_DIR}"
mkdir -p logs

if [[ ! -f "${CHECKPOINTS}" ]]; then
    echo "Missing scale-check checkpoints: ${CHECKPOINTS}" >&2
    exit 1
fi
checkpoint_count="$(wc -l < "${CHECKPOINTS}")"
if [[ "${checkpoint_count}" -ne 1000 ]]; then
    echo "Expected 1000 checkpoints, found ${checkpoint_count}" >&2
    exit 1
fi

generation_job="$(sbatch --parsable hpc/reprover_scale_check_generate.sbatch)"
evaluation_job="$(
    sbatch --parsable \
        --dependency="afterok:${generation_job}" \
        hpc/reprover_scale_check_evaluate.sbatch
)"

echo "Generation job submitted: ${generation_job}"
echo "Dependent evaluation job submitted: ${evaluation_job}"
echo "Monitor with: squeue -j ${generation_job},${evaluation_job}"

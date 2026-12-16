#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
RUN_DIR="${PROJECT_DIR}/data/intermediate/reprover_search_smoke"

cd "${PROJECT_DIR}"
mkdir -p logs

test -f data/intermediate/reprover_full/checkpoints.jsonl
test -f data/processed/final/train.jsonl
test -f data/processed/final/validation.jsonl
test -f data/processed/final/test.jsonl

if [[ -f "${RUN_DIR}/state.json" ]]; then
    echo "A search smoke test already exists at ${RUN_DIR}/state.json." >&2
    echo "It is being preserved. Resume its failed stage rather than overwriting it." >&2
    exit 1
fi

prepare_result="$(sbatch --parsable hpc/reprover_search_prepare.sbatch)"
prepare_job="${prepare_result%%;*}"
previous_job="${prepare_job}"
all_jobs="${prepare_job}"

echo "Preparation job: ${prepare_job}"
for round in {0..7}; do
    generation_result="$(
        sbatch --parsable \
            --dependency="afterok:${previous_job}" \
            --export="ALL,ROUND=${round}" \
            hpc/reprover_search_generate.sbatch
    )"
    generation_job="${generation_result%%;*}"
    evaluation_result="$(
        sbatch --parsable \
            --dependency="afterok:${generation_job}" \
            --export="ALL,ROUND=${round}" \
            hpc/reprover_search_evaluate.sbatch
    )"
    evaluation_job="${evaluation_result%%;*}"
    previous_job="${evaluation_job}"
    all_jobs="${all_jobs},${generation_job},${evaluation_job}"
    echo "Round ${round}: generate=${generation_job} evaluate=${evaluation_job}"
done

finalize_result="$(
    sbatch --parsable \
        --dependency="afterok:${previous_job}" \
        hpc/reprover_search_finalize.sbatch
)"
finalize_job="${finalize_result%%;*}"
all_jobs="${all_jobs},${finalize_job}"

echo "Finalization job: ${finalize_job}"
echo "Monitor the chain with: squeue -j ${all_jobs}"
echo "Inspect the scientific progress with:"
echo "  cd ${PROJECT_DIR}"
echo "  ${SCRATCH}/lean-infoview-tools/python/bin/python -m infoview_data.reprover_search status"

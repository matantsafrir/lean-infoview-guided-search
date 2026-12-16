#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
PYTHON_ENV="${TOOLS_DIR}/python"

cd "${PROJECT_DIR}"
mkdir -p \
    logs \
    hpc/generated_manifests \
    data/shards/mathlib_positive/run_summaries

"${PYTHON_ENV}/bin/infoview-data" partition-mathlib-manifest \
    --manifest manifests/elementary_discrete_math.json \
    --inventory data/intermediate/manifest_inventory/inventory.json \
    --output hpc/generated_manifests \
    --parts 16 \
    --per-file-overhead 200

ARRAY_RESULT="$(sbatch --parsable hpc/extract_torch_array.sbatch)"
ARRAY_JOB_ID="${ARRAY_RESULT%%;*}"
VALIDATION_RESULT="$(
    sbatch --parsable \
        --dependency="afterany:${ARRAY_JOB_ID}" \
        hpc/validate_torch.sbatch
)"
VALIDATION_JOB_ID="${VALIDATION_RESULT%%;*}"

echo "Extraction array submitted: ${ARRAY_JOB_ID}"
echo "Automatic validation submitted: ${VALIDATION_JOB_ID}"
echo "Monitor with: squeue -j ${ARRAY_JOB_ID},${VALIDATION_JOB_ID}"

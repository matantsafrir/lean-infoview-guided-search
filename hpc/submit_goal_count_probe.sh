#!/bin/bash

set -euo pipefail

project_dir="${SCRATCH}/lean-infoview-data"
cd "${project_dir}"
mkdir -p logs

test -f data/intermediate/goal_count_probe/validation_manifest.jsonl
test -f data/intermediate/goal_count_probe/test_manifest.jsonl
test -f data/intermediate/goal_count_probe/matched_test_manifest.jsonl
test -f artifacts/qwen_sft_full/final/model.safetensors

setup_job="$(
    sbatch --parsable hpc/probe_setup.sbatch
)"
extract_job="$(
    sbatch --parsable \
        --dependency="afterok:${setup_job}" \
        hpc/goal_count_probe_extract.sbatch
)"
train_job="$(
    sbatch --parsable \
        --dependency="afterok:${extract_job}" \
        hpc/goal_count_probe_train.sbatch
)"
compare_job="$(
    sbatch --parsable \
        --dependency="afterok:${train_job}" \
        hpc/goal_count_probe_compare.sbatch
)"
analysis_job="$(
    sbatch --parsable \
        --dependency="afterok:${compare_job}" \
        hpc/goal_count_probe_analysis.sbatch
)"

echo "Environment setup submitted: ${setup_job}"
echo "Base/SFT activation extraction submitted: ${extract_job}"
echo "Full 74-task goal-count classifier array submitted: ${train_job}"
echo "Dependent comparison submitted: ${compare_job}"
echo "Dependent analysis submitted: ${analysis_job}"
echo "Monitor with: squeue -j ${setup_job},${extract_job},${train_job},${compare_job},${analysis_job}"

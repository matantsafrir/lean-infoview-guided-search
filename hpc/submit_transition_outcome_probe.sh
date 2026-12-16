#!/bin/bash

set -euo pipefail

project_dir="${SCRATCH}/lean-infoview-data"
cd "${project_dir}"
mkdir -p logs

test -f data/intermediate/reprover_original_transition_full/results.jsonl
test -f artifacts/qwen_sft_full/final/model.safetensors

setup_job="$(
    sbatch --parsable hpc/active_goal_probe_pilot_classifier_setup.sbatch
)"
prepare_job="$(
    sbatch --parsable \
        --dependency="afterok:${setup_job}" \
        hpc/transition_outcome_probe_prepare.sbatch
)"
extract_job="$(
    sbatch --parsable \
        --dependency="afterok:${prepare_job}" \
        hpc/transition_outcome_probe_extract.sbatch
)"
validate_job="$(
    sbatch --parsable \
        --dependency="afterok:${extract_job}" \
        hpc/transition_outcome_probe_validate.sbatch
)"
train_job="$(
    sbatch --parsable \
        --dependency="afterok:${validate_job}" \
        hpc/transition_outcome_probe_train.sbatch
)"
compare_job="$(
    sbatch --parsable \
        --dependency="afterok:${train_job}" \
        hpc/transition_outcome_probe_compare.sbatch
)"

echo "Environment setup submitted: ${setup_job}"
echo "Manifest preparation submitted: ${prepare_job}"
echo "Base/SFT activation extraction submitted: ${extract_job}"
echo "Dependent activation validation submitted: ${validate_job}"
echo "Full 74-task classifier array submitted: ${train_job}"
echo "Dependent comparison submitted: ${compare_job}"
echo "Monitor with: squeue -j ${setup_job},${prepare_job},${extract_job},${validate_job},${train_job},${compare_job}"

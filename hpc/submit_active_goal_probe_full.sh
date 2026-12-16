#!/bin/bash

set -euo pipefail

project_dir="${SCRATCH}/lean-infoview-data"
cd "${project_dir}"
mkdir -p logs

setup_job="$(
    sbatch --parsable hpc/active_goal_probe_pilot_classifier_setup.sbatch
)"
pilot_train_job="$(
    sbatch --parsable \
        --dependency="afterok:${setup_job}" \
        hpc/active_goal_probe_pilot_train.sbatch
)"
pilot_gate_job="$(
    sbatch --parsable \
        --dependency="afterok:${pilot_train_job}" \
        hpc/active_goal_probe_pilot_compare.sbatch
)"
extract_job="$(
    sbatch --parsable \
        --dependency="afterok:${pilot_gate_job}" \
        hpc/active_goal_probe_full_extract.sbatch
)"
validate_job="$(
    sbatch --parsable \
        --dependency="afterok:${extract_job}" \
        hpc/active_goal_probe_full_validate.sbatch
)"
train_job="$(
    sbatch --parsable \
        --dependency="afterok:${setup_job}:${validate_job}" \
        hpc/active_goal_probe_full_train.sbatch
)"
compare_job="$(
    sbatch --parsable \
        --dependency="afterok:${train_job}" \
        hpc/active_goal_probe_full_compare.sbatch
)"

echo "Environment setup submitted: ${setup_job}"
echo "Twenty-control pilot retraining submitted: ${pilot_train_job}"
echo "Dependent pilot control gate submitted: ${pilot_gate_job}"
echo "Full base/SFT activation extraction submitted: ${extract_job}"
echo "Dependent activation validation submitted: ${validate_job}"
echo "Full 74-task layer-classifier array submitted: ${train_job}"
echo "Dependent comparison submitted: ${compare_job}"
echo "Monitor with: squeue -j ${setup_job},${pilot_train_job},${pilot_gate_job},${extract_job},${validate_job},${train_job},${compare_job}"

#!/bin/bash

set -euo pipefail

project_dir="${SCRATCH}/lean-infoview-data"
cd "${project_dir}"
mkdir -p logs

setup_job="$(
    sbatch --parsable hpc/active_goal_probe_pilot_classifier_setup.sbatch
)"
train_job="$(
    sbatch --parsable \
        --dependency="afterok:${setup_job}" \
        hpc/active_goal_probe_pilot_train.sbatch
)"
compare_job="$(
    sbatch --parsable \
        --dependency="afterok:${train_job}" \
        hpc/active_goal_probe_pilot_compare.sbatch
)"

echo "Classifier environment setup submitted: ${setup_job}"
echo "Base/SFT training array submitted: ${train_job}"
echo "Dependent comparison submitted: ${compare_job}"
echo "Monitor with: squeue -j ${setup_job},${train_job},${compare_job}"

#!/bin/bash

set -euo pipefail

project_dir="${SCRATCH}/lean-infoview-data"
cd "${project_dir}"
mkdir -p logs

test -f data/intermediate/goal_count_probe/validation_manifest.jsonl
test -f data/intermediate/goal_count_probe/test_manifest.jsonl
test -f data/intermediate/goal_count_probe/matched_test_manifest.jsonl
test -f data/intermediate/active_goal_probe/activations/full/base/test/state.json
test -f data/intermediate/active_goal_probe/activations/full/sft/test/state.json

setup_job="$(
    sbatch --parsable hpc/active_goal_probe_pilot_classifier_setup.sbatch
)"
train_job="$(
    sbatch --parsable \
        --dependency="afterok:${setup_job}" \
        hpc/goal_count_probe_train.sbatch
)"
compare_job="$(
    sbatch --parsable \
        --dependency="afterok:${train_job}" \
        hpc/goal_count_probe_compare.sbatch
)"

echo "Environment setup submitted: ${setup_job}"
echo "Full 74-task goal-count classifier array submitted: ${train_job}"
echo "Dependent comparison submitted: ${compare_job}"
echo "Monitor with: squeue -j ${setup_job},${train_job},${compare_job}"

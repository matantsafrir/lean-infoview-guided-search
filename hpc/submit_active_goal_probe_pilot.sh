#!/bin/bash

set -euo pipefail

project_dir="${SCRATCH}/lean-infoview-data"
cd "${project_dir}"
mkdir -p logs

extract_job="$(sbatch --parsable hpc/active_goal_probe_pilot_extract.sbatch)"
validate_job="$(
    sbatch --parsable \
        --dependency="afterok:${extract_job}" \
        hpc/active_goal_probe_pilot_validate.sbatch
)"

echo "Pilot extraction array submitted: ${extract_job}"
echo "Dependent validation submitted: ${validate_job}"
echo "Monitor with: squeue -j ${extract_job},${validate_job}"

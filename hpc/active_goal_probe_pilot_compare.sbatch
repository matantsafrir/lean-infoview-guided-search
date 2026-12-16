#!/bin/bash
#SBATCH --job-name=goal-probe-compare
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/goal-probe-compare-%j.out
#SBATCH --error=logs/goal-probe-compare-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" compare-active-goal-probe-pilot

"${PYTHON_ENV}/bin/python" -c '
import json
from pathlib import Path
path = Path("data/intermediate/active_goal_probe/probes/pilot/comparison.json")
gate = json.loads(path.read_text())["quality_gate"]
if not gate["random_control_means_near_chance"]:
    raise SystemExit(
        "Pilot random-label control failed; dependent jobs will not run"
    )
print(
    "Pilot control passed; maximum random-control mean deviation from chance: "
    f"{gate['"'"'maximum_random_control_mean_deviation_from_chance'"'"']:.2%}"
)
'

echo "finished=$(date --iso-8601=seconds)"

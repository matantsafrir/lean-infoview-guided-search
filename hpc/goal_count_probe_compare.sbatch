#!/bin/bash
#SBATCH --job-name=goal-count-merge
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/goal-count-compare-%j.out
#SBATCH --error=logs/goal-count-compare-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
PYTHON_ENV="${SCRATCH}/lean-infoview-tools/python"
export PYTHONUNBUFFERED=1

cd "${PROJECT_DIR}"
mkdir -p logs reports

echo "host=$(hostname)"
echo "started=$(date --iso-8601=seconds)"

"${PYTHON_ENV}/bin/infoview-data" compare-goal-count-probes

"${PYTHON_ENV}/bin/python" -c '
import json
from pathlib import Path
path = Path("data/intermediate/goal_count_probe/probes/full/comparison.json")
gate = json.loads(path.read_text())["quality_gate"]
if not gate["random_control_means_near_chance"]:
    raise SystemExit("Goal-count random-label control failed")
print(
    "Goal-count controls passed; maximum mean deviation from chance: "
    f"{gate['"'"'maximum_random_control_mean_deviation'"'"']:.2%}"
)
'

echo "finished=$(date --iso-8601=seconds)"

#!/bin/bash
#SBATCH --job-name=lean-infoview-setup
#SBATCH --account=torch_pr_40_general
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=logs/setup-%j.out
#SBATCH --error=logs/setup-%j.err

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
TOOLS_DIR="${SCRATCH}/lean-infoview-tools"
export ELAN_HOME="${TOOLS_DIR}/elan"
PYTHON_ENV="${TOOLS_DIR}/python"
export PATH="${ELAN_HOME}/bin:${PATH}"

echo "host=$(hostname)"
echo "project=${PROJECT_DIR}"
echo "started=$(date --iso-8601=seconds)"

mkdir -p "${TOOLS_DIR}"
if [[ ! -x "${ELAN_HOME}/bin/elan" ]]; then
    SETUP_TMP="$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lean-infoview-setup.XXXXXX")"
    curl --fail --location --proto '=https' --tlsv1.2 \
        https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh \
        --output "${SETUP_TMP}/elan-init.sh"
    sh "${SETUP_TMP}/elan-init.sh" -y --no-modify-path
fi

python3 -m venv "${PYTHON_ENV}"
"${PYTHON_ENV}/bin/python" -m pip install --upgrade pip
"${PYTHON_ENV}/bin/python" -m pip install -e "${PROJECT_DIR}[dev]"

cd "${PROJECT_DIR}/lean"
lake update
lake exe cache get
lake build

cd "${PROJECT_DIR}"
"${PYTHON_ENV}/bin/python" -m pytest -q

LEAN_VERSION="$(cd "${PROJECT_DIR}/lean" && lean --version | head -n 1)"
echo "lean=${LEAN_VERSION}"
echo "python=$("${PYTHON_ENV}/bin/python" --version)"
echo "finished=$(date --iso-8601=seconds)"

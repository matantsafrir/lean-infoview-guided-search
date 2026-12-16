"""Run Lean proof-state extraction for local fixture declarations."""

from __future__ import annotations

import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LEAN_PROJECT = PROJECT_ROOT / "lean"
DEFAULT_FIXTURE_OUTPUT = PROJECT_ROOT / "data" / "raw" / "fixtures"


def extract_fixtures(output_dir: Path = DEFAULT_FIXTURE_OUTPUT) -> Path:
    """Extract raw tactic proof-state traces from the fixture Lean project."""
    destination = output_dir.expanduser().resolve()
    command = [
        "lake",
        "exe",
        "infoview_extract",
        "--modules",
        "InfoviewFixtures",
        "--source-root",
        ".",
        "--proof-states",
        "--output",
        str(destination),
    ]
    subprocess.run(command, cwd=LEAN_PROJECT, check=True)
    return destination / "data" / "proof-states" / "train.jsonl"

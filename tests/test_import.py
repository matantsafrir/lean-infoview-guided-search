"""Minimal package and command-line smoke tests."""

from infoview_data import __version__
from infoview_data.cli import build_parser


def test_package_imports() -> None:
    assert __version__ == "0.1.0"


def test_cli_program_name() -> None:
    assert build_parser().prog == "infoview-data"


def test_final_experiment_commands_are_registered() -> None:
    parser = build_parser()
    for command in (
        "prepare-goal-count-probe",
        "prepare-qwen-heldout-test",
        "merge-qwen-heldout-test",
    ):
        assert parser.parse_args([command]).command == command

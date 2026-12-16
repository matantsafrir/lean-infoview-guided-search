"""Smoke tests for the initial project scaffold."""

from infoview_data import __version__
from infoview_data.cli import build_parser


def test_package_imports() -> None:
    assert __version__ == "0.1.0"


def test_cli_program_name() -> None:
    assert build_parser().prog == "infoview-data"


def test_extract_fixtures_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["extract-fixtures"])
    assert args.command == "extract-fixtures"


def test_build_fixture_prefixes_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["build-fixture-prefixes"])
    assert args.command == "build-fixture-prefixes"
    assert args.engine == "incremental"


def test_reference_prefix_engine_can_be_selected() -> None:
    args = build_parser().parse_args(
        ["build-fixture-prefixes", "--engine", "reference"]
    )
    assert args.engine == "reference"


def test_build_fixture_training_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["build-fixture-training"])
    assert args.command == "build-fixture-training"


def test_context_pilot_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["extract-context-pilot"])
    assert args.command == "extract-context-pilot"


def test_mathlib_pilot_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["build-mathlib-pilot"])
    assert args.command == "build-mathlib-pilot"


def test_mathlib_pilot_report_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["build-mathlib-pilot-report"])
    assert args.command == "build-mathlib-pilot-report"


def test_mathlib_stage2_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["build-mathlib-stage2"])
    assert args.command == "build-mathlib-stage2"


def test_mathlib_stage2_reference_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["verify-mathlib-stage2-reference"])
    assert args.command == "verify-mathlib-stage2-reference"


def test_corpus_inventory_subcommand_is_registered() -> None:
    args = build_parser().parse_args(["build-corpus-inventory"])
    assert args.command == "build-corpus-inventory"

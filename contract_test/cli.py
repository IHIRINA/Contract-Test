"""Owner 王毅达: compose modules and translate outcomes into process exit codes.

Exit codes: 0 = tests passed, 1 = tests failed, 2 = the run could not be
completed (arguments, loading, or file writes). Code 2 wins over 1 because a
half-written report is a configuration problem, not a test outcome.
"""

import argparse
import os
import sys
from pathlib import Path

from .contract_runner import run_suite
from .coverage_tracker import CoverageTracker
from .loader import TestLoadError, load_tests
from .reporter import print_report, write_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="contract-test",
        description="Run unittest cases with contract-aware reports.",
    )
    parser.add_argument("module", help="Dotted import path, e.g. examples.math_ops_test")
    parser.add_argument("--no-coverage", action="store_true", help="Skip coverage measurement")
    parser.add_argument("--coverage-source", action="append", default=[], metavar="PACKAGE_OR_PATH",
                        help="Measure this package or path (repeatable); defaults to the working directory")
    parser.add_argument("--include-framework", action="store_true",
                        help="Also measure the contract_test package itself, excluded by default")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"),
                        help="Directory holding the .coverage data file (default: artifacts)")
    parser.add_argument("--html-dir", type=Path, metavar="DIR",
                        help="Write an HTML coverage report to DIR")
    parser.add_argument("--json", type=Path, metavar="PATH", help="Write a structured run summary")
    parser.add_argument("--verbose", action="store_true", help="Include exception tracebacks")
    return parser


def _warn(message: str) -> None:
    print(f"Warning: {message}", file=sys.stderr)


def _ensure_working_directory_is_importable() -> None:
    """Make `contract-test my.module_test` work from the directory holding it.

    `python main.py` gets this for free (sys.path[0] is the script directory),
    but a console script starts in Scripts/, so a module next to the user is
    otherwise reported as "No module named ...".
    """
    cwd = os.getcwd()
    if cwd not in sys.path:
        sys.path.insert(0, cwd)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _ensure_working_directory_is_importable()

    if args.no_coverage:
        if args.coverage_source:
            _warn("--coverage-source is ignored because --no-coverage was given.")
        if args.html_dir is not None:
            _warn("--html-dir is ignored because --no-coverage was given.")
        if args.include_framework:
            _warn("--include-framework is ignored because --no-coverage was given.")
    elif not args.coverage_source:
        _warn("--coverage-source not given; measuring the whole working directory.")

    try:
        tracker = None if args.no_coverage else CoverageTracker(
            args.coverage_source, args.output_dir,
            include_framework=True if args.include_framework else None)
        if tracker is not None:
            tracker.start()
        try:
            # Start measurement before importing the target module.
            suite = load_tests(args.module)
            summary = run_suite(suite)
        finally:
            if tracker is not None:
                tracker.stop()
        print_report(summary, sys.stdout, verbose=args.verbose)
        if tracker is not None:
            tracker.report(sys.stdout)
            if args.html_dir is not None:
                written = tracker.html_report(args.html_dir)
                if written is None:
                    _warn(f"no coverage data recorded; {args.html_dir} was not written")
                else:
                    print(f"\nHTML coverage: {written}")
        if args.json is not None:
            write_json(summary, args.json)
        return 0 if summary.successful else 1
    except (TestLoadError, OSError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except SystemExit as exc:
        # A target module that calls sys.exit() while being imported must not be
        # reported as a passing run; exit code 2 means "the run did not happen".
        print(f"Configuration error: {args.module} exited during import (code {exc.code})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

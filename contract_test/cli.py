"""Owner D: compose modules and translate outcomes into process exit codes."""

import argparse
import sys
from pathlib import Path

from .contract_runner import run_suite
from .coverage_tracker import CoverageTracker
from .loader import TestLoadError, load_tests
from .reporter import print_report, write_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run unittest cases with contract-aware reports.")
    parser.add_argument("module", help="Dotted import path, e.g. examples.math_ops_test")
    parser.add_argument("--no-coverage", action="store_true")
    parser.add_argument("--coverage-source", action="append", default=[], metavar="PACKAGE_OR_PATH")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"))
    parser.add_argument("--json", type=Path, metavar="PATH", help="Write a structured run summary")
    parser.add_argument("--verbose", action="store_true", help="Include exception tracebacks")
    args = parser.parse_args(argv)

    try:
        tracker = None if args.no_coverage else CoverageTracker(args.coverage_source, args.output_dir)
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
        if args.json is not None:
            write_json(summary, args.json)
        return 0 if summary.successful else 1
    except (TestLoadError, OSError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

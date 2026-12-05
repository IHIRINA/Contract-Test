"""Owner D: record target lines, including module import-time execution."""

from pathlib import Path
from typing import TextIO

import coverage
from coverage.exceptions import NoDataError


class CoverageTracker:
    def __init__(self, sources: list[str], output_dir: Path):
        output_dir.mkdir(parents=True, exist_ok=True)
        self._coverage = coverage.Coverage(
            source=sources or [str(Path.cwd())],
            data_file=str(output_dir / ".coverage"),
            omit=[
                "*/.venv/*", "*/contract_test/*", "*/tests/*", "*/main.py",
                "*/test_*.py", "*/*_test.py", "*/examples/demo_failures.py",
            ],
        )

    def start(self) -> None:
        self._coverage.start()

    def stop(self) -> None:
        self._coverage.stop()
        self._coverage.save()

    def report(self, stream: TextIO) -> None:
        print("\nLine coverage:", file=stream)
        try:
            self._coverage.report(file=stream, show_missing=True)
        except NoDataError:
            print("No target source lines were recorded; check --coverage-source.", file=stream)

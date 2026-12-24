"""Owner 王毅达: record target lines, including module import-time execution."""

from pathlib import Path
from typing import TextIO

import coverage
from coverage.exceptions import NoDataError

# Exclusion patterns that apply to every run. The framework package is added
# separately so that it can be measured on request (see include_framework).
DEFAULT_OMIT = [
    "*/.venv/*",
    "*/envs/*",
    "*/.conda/*",
    "*/tests/*",
    "*/main.py",
    "*/test_*.py",
    "*/*_test.py",
    "*/examples/demo_failures.py",
]

FRAMEWORK_OMIT = "*/contract_test/*"


def _mentions_framework(sources: list[str]) -> bool:
    """Naming the package as a source is itself a request to measure it."""
    return any(Path(source).name == "contract_test" or source.startswith("contract_test.")
               for source in sources)


class CoverageTracker:
    def __init__(self, sources: list[str], output_dir: Path, *, include_framework: bool | None = None):
        output_dir.mkdir(parents=True, exist_ok=True)
        if include_framework is None:
            include_framework = _mentions_framework(sources)
        omit = list(DEFAULT_OMIT)
        if not include_framework:
            omit.append(FRAMEWORK_OMIT)
        self._coverage = coverage.Coverage(
            source=sources or [str(Path.cwd())],
            data_file=str(output_dir / ".coverage"),
            omit=omit,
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

    def html_report(self, directory: Path, *, title: str = "Contract-Test coverage") -> Path | None:
        """Write an HTML report; return None when nothing was measured.

        Called after stop(), so the data file is already saved and a failing
        test run still produces a report.
        """
        directory.mkdir(parents=True, exist_ok=True)
        try:
            self._coverage.html_report(directory=str(directory), title=title)
        except NoDataError:
            return None
        return directory

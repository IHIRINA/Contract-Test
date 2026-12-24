"""Owner 刘思泽: render structured records without importing the execution engine."""

import json
from collections import Counter
from pathlib import Path
from typing import TextIO

from .models import RunSummary

LABELS = {
    "passed": "PASS",
    "assertion_failure": "ASSERTION FAILURE",
    "contract_violation": "CONTRACT VIOLATION",
    "error": "ERROR",
    "skipped": "SKIP",
    "expected_failure": "EXPECTED FAILURE",
    "unexpected_success": "UNEXPECTED SUCCESS",
}


def print_report(summary: RunSummary, stream: TextIO, *, verbose: bool = False) -> None:
    for record in summary.records:
        print(f"[{LABELS[record.status]}] {record.test_id} ({record.duration:.3f}s)", file=stream)
        if record.contract is not None:
            kind = "Precondition" if record.contract.kind == "require" else "Postcondition"
            print(f"    {kind} in {record.contract.function}", file=stream)
        if record.message:
            print("    Original message:", file=stream)
            for line in record.message.splitlines():
                print(f"        {line}", file=stream)
        if verbose and record.traceback:
            print(record.traceback, file=stream)
    counts = Counter(record.status for record in summary.records)
    print(f"\nRan {summary.tests_run} tests in {summary.duration:.3f}s: "
          f"{'OK' if summary.successful else 'FAILED'}", file=stream)
    if counts:
        print("Result events: " + ", ".join(f"{key}={value}" for key, value in counts.items()), file=stream)


def write_json(summary: RunSummary, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

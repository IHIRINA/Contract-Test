"""Shared interfaces. Coordinate changes with all four module owners."""

from dataclasses import asdict, dataclass, field
from typing import Literal

Status = Literal[
    "passed", "assertion_failure", "contract_violation", "error", "skipped",
    "expected_failure", "unexpected_success",
]


@dataclass(frozen=True)
class TestRecord:
    test_id: str
    status: Status
    duration: float
    message: str = ""
    traceback: str = ""


@dataclass
class RunSummary:
    tests_run: int
    duration: float
    successful: bool
    records: list[TestRecord] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ContractInfo:
    kind: Literal["require", "ensure"]
    description: str
    condition_source: str

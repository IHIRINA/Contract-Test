"""Shared interfaces. Coordinate changes with all four module owners."""

from dataclasses import asdict, dataclass, field
from typing import Literal

Status = Literal[
    "passed", "assertion_failure", "contract_violation", "error", "skipped",
    "expected_failure", "unexpected_success",
]


@dataclass(frozen=True)
class ContractViolationDetail:
    kind: Literal["require", "ensure"]
    function: str
    condition: str
    location: str
    values: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class TestRecord:
    test_id: str
    status: Status
    duration: float
    message: str = ""
    traceback: str = ""
    contract: ContractViolationDetail | None = None


@dataclass
class RunSummary:
    tests_run: int
    duration: float
    successful: bool
    records: list[TestRecord] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        for record in data["records"]:
            if record["contract"] is None:
                del record["contract"]
        return data


@dataclass(frozen=True)
class ContractInfo:
    kind: Literal["require", "ensure"]
    description: str
    condition_source: str

"""Shared, language-agnostic result and snapshot types for the eval harness."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FileStatus(Enum):
    ADDED = "added"
    MODIFIED = "modified"
    DELETED = "deleted"


class Mode(Enum):
    CODE = "code"
    FULL = "full"


class Verdict(Enum):
    PASS = "PASS"
    FAIL = "FAIL"


@dataclass(frozen=True, slots=True)
class ChangedFile:
    """One file in a PR diff, normalized to a fixture-relative path."""

    path: str
    status: FileStatus
    added_lines: tuple[int, ...]
    added_count: int
    removed_count: int


@dataclass(frozen=True, slots=True)
class Diff:
    files: tuple[ChangedFile, ...]
    added_total: int
    removed_total: int


@dataclass(frozen=True, slots=True)
class PrSnapshot:
    """Materialized PR: base and head trees scoped to the fixture, plus the diff."""

    pr_ref: str
    head_sha: str
    base_root: Path
    head_root: Path
    diff: Diff
    diff_text: str


@dataclass(frozen=True, slots=True)
class Assertion:
    """A per-case hard expectation, e.g. 'new constant must be Final in constants.py'."""

    id: str
    kind: str
    file: str
    detail: str


@dataclass(frozen=True, slots=True)
class CaseSpec:
    """A loaded eval case: which fixture, what to run, and the task prompt."""

    case_id: str
    fixture: str
    kind: str
    pr_size_min: int
    pr_size_max: int
    checks: tuple[str, ...]
    critics: tuple[str, ...]
    assertions: tuple["Assertion", ...]
    task_text: str


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Outcome of one deterministic gate; passed is a hard pass/fail."""

    name: str
    passed: bool
    summary: str
    violations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CriticResult:
    """A judge agent's 0-100 score on one dimension, with rationale."""

    dimension: str
    score: int
    rationale: str
    offending: tuple[str, ...] = ()
    errored: bool = False


@dataclass(frozen=True, slots=True)
class CiStatus:
    checked: bool
    green: bool
    mergeable: bool
    detail: str


@dataclass(frozen=True, slots=True)
class EvalResult:
    case_id: str
    pr_ref: str
    head_sha: str
    mode: Mode
    checks: tuple[CheckResult, ...]
    critics: tuple[CriticResult, ...]
    ci: CiStatus | None
    critic_threshold: int
    verdict: Verdict

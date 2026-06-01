"""Gate: the PR's diff churn must fall within the case's expected size band."""

from harness.types import CheckResult, PrSnapshot

NAME = "pr-size"


def run_pr_size(*, snapshot: PrSnapshot, min_lines: int, max_lines: int) -> CheckResult:
    churn = snapshot.diff.added_total + snapshot.diff.removed_total
    passed = min_lines <= churn <= max_lines
    summary = f"{churn} lines changed (expected {min_lines}..{max_lines})"
    violations = () if passed else (f"churn {churn} outside {min_lines}..{max_lines}",)
    return CheckResult(name=NAME, passed=passed, summary=summary, violations=violations)

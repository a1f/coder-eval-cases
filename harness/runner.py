"""Orchestrate one eval: materialize the PR, run gates + critics, build a verdict."""

import tempfile
from collections.abc import Callable
from pathlib import Path

from harness.case import load_case
from harness.checks.assertions import run_assertions
from harness.checks.file_placement import run_file_placement
from harness.checks.func_size import run_func_size
from harness.checks.pr_size import run_pr_size
from harness.checks.pyguard_check import run_pyguard
from harness.constants import (
    CASES_ROOT,
    DEFAULT_CRITIC_THRESHOLD,
    DEFAULT_JUDGE_CMD,
    FIXTURES_ROOT,
    MAX_FUNCTION_LINES,
)
from harness.critics.run_critic import run_critic
from harness.gitpr import fetch_ci_status, materialize_local, materialize_pr
from harness.types import (
    CaseSpec,
    CheckResult,
    CiStatus,
    CriticResult,
    EvalResult,
    Mode,
    PrSnapshot,
    Verdict,
)


def _run_check(*, name: str, snapshot: PrSnapshot, case: CaseSpec) -> CheckResult:
    runners: dict[str, Callable[[], CheckResult]] = {
        "pyguard": lambda: run_pyguard(snapshot=snapshot),
        "func-size": lambda: run_func_size(snapshot=snapshot, max_lines=MAX_FUNCTION_LINES),
        "file-placement": lambda: run_file_placement(snapshot=snapshot),
        "pr-size": lambda: run_pr_size(
            snapshot=snapshot, min_lines=case.pr_size_min, max_lines=case.pr_size_max
        ),
        "assertions": lambda: run_assertions(snapshot=snapshot, assertions=case.assertions),
    }
    runner = runners.get(name)
    if runner is None:
        return CheckResult(name=name, passed=False, summary=f"unknown check '{name}'")
    return runner()


def _verdict(
    *,
    checks: tuple[CheckResult, ...],
    critics: tuple[CriticResult, ...],
    ci: CiStatus | None,
    threshold: int,
) -> Verdict:
    if not checks and not critics:
        return Verdict.FAIL  # a case with no gates and no critics scores nothing
    if not all(c.passed for c in checks):
        return Verdict.FAIL
    scored = [c for c in critics if not c.errored]
    if critics and not scored:
        return Verdict.FAIL  # every critic failed to produce a score
    if scored and sum(c.score for c in scored) / len(scored) < threshold:
        return Verdict.FAIL
    if ci is not None and ci.checked and not (ci.green and ci.mergeable):
        return Verdict.FAIL
    return Verdict.PASS


def _materialize(
    *, pr_ref: str, fixture_dir: Path, fixture_subdir: str, workdir: Path
) -> PrSnapshot:
    if Path(pr_ref).is_file():
        return materialize_local(fixture_dir=fixture_dir, diff_path=Path(pr_ref), workdir=workdir)
    return materialize_pr(pr_url=pr_ref, fixture_subdir=fixture_subdir, workdir=workdir)


def _maybe_ci(*, mode: Mode, pr_ref: str) -> CiStatus | None:
    if mode is not Mode.FULL or Path(pr_ref).is_file():
        return None
    return fetch_ci_status(pr_url=pr_ref)


def _run_critics(
    *, case: CaseSpec, snapshot: PrSnapshot, judge_cmd: str
) -> tuple[CriticResult, ...]:
    return tuple(
        run_critic(dimension=d, snapshot=snapshot, task_text=case.task_text, judge_cmd=judge_cmd)
        for d in case.critics
    )


def run_eval(
    *,
    repo_root: Path,
    case_id: str,
    pr_ref: str,
    mode: Mode = Mode.CODE,
    judge_cmd: str = DEFAULT_JUDGE_CMD,
    threshold: int = DEFAULT_CRITIC_THRESHOLD,
) -> EvalResult:
    """Run every gate and critic the case declares and reduce them to a verdict."""
    case = load_case(cases_root=repo_root / CASES_ROOT, case_id=case_id)
    fixture_dir = repo_root / FIXTURES_ROOT / case.fixture
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = _materialize(
            pr_ref=pr_ref,
            fixture_dir=fixture_dir,
            fixture_subdir=f"{FIXTURES_ROOT}/{case.fixture}",
            workdir=Path(tmp),
        )
        checks = tuple(_run_check(name=n, snapshot=snapshot, case=case) for n in case.checks)
        critics = _run_critics(case=case, snapshot=snapshot, judge_cmd=judge_cmd)
        ci = _maybe_ci(mode=mode, pr_ref=pr_ref)
        return _assemble(
            case_id=case_id,
            mode=mode,
            snapshot=snapshot,
            checks=checks,
            critics=critics,
            ci=ci,
            threshold=threshold,
        )


def _assemble(
    *,
    case_id: str,
    mode: Mode,
    snapshot: PrSnapshot,
    checks: tuple[CheckResult, ...],
    critics: tuple[CriticResult, ...],
    ci: CiStatus | None,
    threshold: int,
) -> EvalResult:
    return EvalResult(
        case_id=case_id,
        pr_ref=snapshot.pr_ref,
        head_sha=snapshot.head_sha,
        mode=mode,
        checks=checks,
        critics=critics,
        ci=ci,
        critic_threshold=threshold,
        verdict=_verdict(checks=checks, critics=critics, ci=ci, threshold=threshold),
    )

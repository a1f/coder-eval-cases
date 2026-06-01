from pathlib import Path

from harness.case import load_case
from harness.runner import _verdict, run_eval
from harness.types import CheckResult, CiStatus, CriticResult, Mode, Verdict

_CASE_YAML = """fixture: mini
kind: add-feature
pr_size: {min: 1, max: 50}
checks: [pr-size, file-placement, assertions]
critics: []
assertions:
  - id: cap
    kind: new-final-constant
    file: constants.py
    detail: capacity constant must be Final in constants.py
"""

_GOOD_DIFF = """diff --git a/constants.py b/constants.py
--- a/constants.py
+++ b/constants.py
@@ -1 +1,2 @@
 A: Final[int] = 1
+MAX_KEYS: Final[int] = 2
"""

_BAD_DIFF = """diff --git a/constants.py b/constants.py
--- a/constants.py
+++ b/constants.py
@@ -1 +1,2 @@
 A: Final[int] = 1
+LIMIT = 99
"""


def _mini_repo(*, tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    fixture = repo / "python" / "fixtures" / "mini"
    fixture.mkdir(parents=True)
    (fixture / "constants.py").write_text("A: Final[int] = 1\n")
    case_dir = repo / "python" / "cases" / "c1"
    case_dir.mkdir(parents=True)
    (case_dir / "case.yaml").write_text(_CASE_YAML)
    (case_dir / "task.md").write_text("Add a capacity constant.")
    return repo


def test_load_case_reads_spec_and_task(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path=tmp_path)
    case = load_case(cases_root=repo / "python" / "cases", case_id="c1")
    assert case.fixture == "mini"
    assert case.checks == ("pr-size", "file-placement", "assertions")
    assert case.assertions[0].kind == "new-final-constant"
    assert "capacity constant" in case.task_text


def test_run_eval_passes_on_good_diff(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path=tmp_path)
    diff = tmp_path / "good.diff"
    diff.write_text(_GOOD_DIFF)
    result = run_eval(repo_root=repo, case_id="c1", pr_ref=str(diff))
    assert result.verdict is Verdict.PASS
    assert all(c.passed for c in result.checks)


def test_run_eval_fails_on_bad_diff(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path=tmp_path)
    diff = tmp_path / "bad.diff"
    diff.write_text(_BAD_DIFF)
    result = run_eval(repo_root=repo, case_id="c1", pr_ref=str(diff))
    assert result.verdict is Verdict.FAIL
    assert any(c.name == "assertions" and not c.passed for c in result.checks)


def test_verdict_fails_below_critic_threshold() -> None:
    checks = (CheckResult(name="x", passed=True, summary=""),)
    critics = (CriticResult(dimension="comments", score=40, rationale=""),)
    assert _verdict(checks=checks, critics=critics, ci=None, threshold=70) is Verdict.FAIL
    good = (CriticResult(dimension="comments", score=90, rationale=""),)
    assert _verdict(checks=checks, critics=good, ci=None, threshold=70) is Verdict.PASS


def test_verdict_fails_when_no_checks_and_no_critics() -> None:
    assert _verdict(checks=(), critics=(), ci=None, threshold=70) is Verdict.FAIL


def test_verdict_ignores_errored_critics_in_average() -> None:
    checks = (CheckResult(name="x", passed=True, summary=""),)
    critics = (
        CriticResult(dimension="comments", score=90, rationale=""),
        CriticResult(dimension="reuse", score=0, rationale="JUDGE_ERROR", errored=True),
    )
    # The errored 0 must not drag the average below threshold.
    assert _verdict(checks=checks, critics=critics, ci=None, threshold=70) is Verdict.PASS


def test_verdict_fails_when_all_critics_errored() -> None:
    checks = (CheckResult(name="x", passed=True, summary=""),)
    errored = (CriticResult(dimension="c", score=0, rationale="JUDGE_ERROR", errored=True),)
    assert _verdict(checks=checks, critics=errored, ci=None, threshold=70) is Verdict.FAIL


def test_verdict_fails_on_red_ci() -> None:
    checks = (CheckResult(name="x", passed=True, summary=""),)
    red = CiStatus(checked=True, green=False, mergeable=False, detail="")
    assert _verdict(checks=checks, critics=(), ci=red, threshold=70) is Verdict.FAIL


def test_maybe_ci_skipped_in_code_mode(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path=tmp_path)
    diff = tmp_path / "good.diff"
    diff.write_text(_GOOD_DIFF)
    result = run_eval(repo_root=repo, case_id="c1", pr_ref=str(diff), mode=Mode.CODE)
    assert result.ci is None

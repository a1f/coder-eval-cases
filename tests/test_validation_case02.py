"""End-to-end proof that the harness distinguishes a good answer from a bad one.

Runs the real eval pipeline against the redis fixture with hand-made known-good
and known-bad diffs for case 02, using a stub judge so the test stays hermetic.
The bad diff hardcodes a magic number instead of a Final constant, so it must
fail the assertions gate while the good diff passes everything.
"""

import sys
from pathlib import Path

from harness.runner import run_eval
from harness.types import Verdict

_REPO_ROOT = Path(__file__).resolve().parents[1]
_CASE = "02-add-config-constant"
_VALIDATION = _REPO_ROOT / "python" / "cases" / _CASE / "_validation"


def _stub_judge(*, tmp_path: Path) -> str:
    stub = tmp_path / "judge.py"
    verdict = '{"score": 95, "rationale": "clean", "offending": []}'
    stub.write_text(f"import sys\nsys.stdin.read()\nprint({verdict!r})\n")
    return f"{sys.executable} {stub}"


def test_good_diff_passes(tmp_path: Path) -> None:
    result = run_eval(
        repo_root=_REPO_ROOT,
        case_id=_CASE,
        pr_ref=str(_VALIDATION / "good.diff"),
        judge_cmd=_stub_judge(tmp_path=tmp_path),
    )
    failed = [c.name for c in result.checks if not c.passed]
    assert result.verdict is Verdict.PASS, f"unexpected gate failures: {failed}"


def test_bad_diff_fails_on_assertions(tmp_path: Path) -> None:
    result = run_eval(
        repo_root=_REPO_ROOT,
        case_id=_CASE,
        pr_ref=str(_VALIDATION / "bad.diff"),
        judge_cmd=_stub_judge(tmp_path=tmp_path),
    )
    assert result.verdict is Verdict.FAIL
    assertions = next(c for c in result.checks if c.name == "assertions")
    assert not assertions.passed
    assert any("Final constant" in v for v in assertions.violations)

import json
from pathlib import Path

from harness.report import render_stdout, write_json
from harness.types import CheckResult, CriticResult, EvalResult, Mode, Verdict


def _result(*, verdict: Verdict = Verdict.PASS) -> EvalResult:
    return EvalResult(
        case_id="02-add-config-constant",
        pr_ref="local.diff",
        head_sha="abc123",
        mode=Mode.CODE,
        checks=(
            CheckResult(name="pr-size", passed=True, summary="12 lines (1..200)"),
            CheckResult(
                name="assertions",
                passed=verdict is Verdict.PASS,
                summary="capacity constant",
                violations=()
                if verdict is Verdict.PASS
                else ("no new Final constant in constants.py",),
            ),
        ),
        critics=(CriticResult(dimension="comments", score=88, rationale="explains why"),),
        ci=None,
        critic_threshold=70,
        verdict=verdict,
    )


def test_render_stdout_shows_verdict_and_gates() -> None:
    text = render_stdout(result=_result())
    assert "VERDICT: PASS" in text
    assert "pr-size" in text
    assert "comments" in text
    assert "88" in text


def test_render_stdout_lists_violations_for_failed_gate() -> None:
    text = render_stdout(result=_result(verdict=Verdict.FAIL))
    assert "VERDICT: FAIL" in text
    assert "no new Final constant in constants.py" in text


def test_write_json_round_trips_enums_to_values(tmp_path: Path) -> None:
    out = write_json(result=_result(), results_root=tmp_path)
    assert out == tmp_path / "02-add-config-constant" / "abc123.json"
    data = json.loads(out.read_text())
    assert data["verdict"] == "PASS"
    assert data["mode"] == "code"
    assert data["checks"][0]["name"] == "pr-size"

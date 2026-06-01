import sys
from pathlib import Path

from harness.critics.run_critic import _extract_json, run_critic
from harness.types import Diff, PrSnapshot


def _snapshot() -> PrSnapshot:
    return PrSnapshot(
        pr_ref="t",
        head_sha="t",
        base_root=Path("/tmp"),
        head_root=Path("/tmp"),
        diff=Diff(files=(), added_total=0, removed_total=0),
        diff_text="diff --git a/x b/x\n+x = 1\n",
    )


def _stub_judge(*, tmp_path: Path, prints: str) -> str:
    stub = tmp_path / "judge.py"
    stub.write_text(f"import sys\nsys.stdin.read()\nprint({prints!r})\n")
    return f"{sys.executable} {stub}"


def test_extract_json_handles_bare_object() -> None:
    assert _extract_json(raw='{"score": 5}') == {"score": 5}


def test_extract_json_handles_fenced_block() -> None:
    raw = 'Here is my verdict:\n```json\n{"score": 80, "rationale": "ok"}\n```\n'
    assert _extract_json(raw=raw) == {"score": 80, "rationale": "ok"}


def test_extract_json_returns_none_on_garbage() -> None:
    assert _extract_json(raw="no json here") is None


def test_run_critic_parses_judge_score(tmp_path: Path) -> None:
    judge = _stub_judge(
        tmp_path=tmp_path, prints='{"score": 88, "rationale": "clean", "offending": []}'
    )
    result = run_critic(
        dimension="comments", snapshot=_snapshot(), task_text="add a constant", judge_cmd=judge
    )
    assert result.score == 88
    assert result.rationale == "clean"


def test_run_critic_clamps_and_reports_judge_error(tmp_path: Path) -> None:
    garbage = _stub_judge(tmp_path=tmp_path, prints="totally not json")
    result = run_critic(
        dimension="comments", snapshot=_snapshot(), task_text="x", judge_cmd=garbage
    )
    assert result.score == 0
    assert result.rationale.startswith("JUDGE_ERROR")


def test_run_critic_handles_null_score_without_crashing(tmp_path: Path) -> None:
    judge = _stub_judge(tmp_path=tmp_path, prints='{"score": null, "rationale": "x"}')
    result = run_critic(dimension="comments", snapshot=_snapshot(), task_text="x", judge_cmd=judge)
    assert result.errored
    assert result.score == 0


def test_run_critic_errors_on_empty_judge_cmd() -> None:
    result = run_critic(dimension="comments", snapshot=_snapshot(), task_text="x", judge_cmd="")
    assert result.errored
    assert result.rationale.startswith("JUDGE_ERROR")


def test_run_critic_unknown_dimension() -> None:
    result = run_critic(dimension="nope", snapshot=_snapshot(), task_text="x", judge_cmd="true")
    assert result.score == 0
    assert "unknown critic" in result.rationale

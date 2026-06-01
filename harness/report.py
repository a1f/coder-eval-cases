"""Render an EvalResult to a human summary (stdout) and a machine artifact (JSON)."""

import json
from dataclasses import asdict
from enum import Enum
from pathlib import Path
from typing import Any

from harness.types import CheckResult, CriticResult, EvalResult


def _mark(*, passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _fmt_check(*, check: CheckResult) -> str:
    head = f"  {_mark(passed=check.passed):4}  {check.name:<15} {check.summary}"
    lines = [head]
    lines.extend(f"          - {v}" for v in check.violations)
    return "\n".join(lines)


def _fmt_critic(*, critic: CriticResult, threshold: int) -> str:
    if critic.errored:
        flag, shown = "E", "err"
    else:
        flag, shown = (" " if critic.score >= threshold else "!"), str(critic.score)
    head = f"  {flag}{shown:>3}  {critic.dimension:<15} {critic.rationale}"
    lines = [head]
    lines.extend(f"          - {o}" for o in critic.offending)
    return "\n".join(lines)


def _critics_section(*, result: EvalResult) -> list[str]:
    out = [f"Critics (threshold {result.critic_threshold}):"]
    if not result.critics:
        return [*out, "  (none configured)"]
    out.extend(_fmt_critic(critic=c, threshold=result.critic_threshold) for c in result.critics)
    return out


def _ci_line(*, result: EvalResult) -> str:
    if result.ci is not None and result.ci.checked:
        ci = result.ci
        return f"CI:    green={ci.green} mergeable={ci.mergeable} ({ci.detail})"
    return "CI:    (not checked — code mode or local diff)"


def render_stdout(*, result: EvalResult) -> str:
    """Build the terminal summary; the verdict line is the headline result."""
    out = [
        f"=== Eval: {result.case_id} ===",
        f"PR:    {result.pr_ref}  ({result.head_sha})",
        f"Mode:  {result.mode.value}",
        "",
        "Deterministic gates:",
        *(_fmt_check(check=c) for c in result.checks),
        "",
        *_critics_section(result=result),
        "",
        _ci_line(result=result),
        "",
        f"VERDICT: {result.verdict.value}",
    ]
    return "\n".join(out)


def _to_jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    raise TypeError(f"not JSON-serializable: {type(value)!r}")


def write_json(*, result: EvalResult, results_root: Path) -> Path:
    """Persist the full result under results/<case>/<sha>.json for trend tracking."""
    out_dir = results_root / result.case_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{result.head_sha}.json"
    payload = json.dumps(asdict(result), indent=2, default=_to_jsonable)
    out_path.write_text(payload, encoding="utf-8")
    return out_path

"""Run an independent judge agent over a PR diff for one critic dimension.

The judge is whatever headless CLI the user configures (default `claude -p`),
kept separate from the agent under test to avoid self-scoring bias. The rubric
lives in agents/<dimension>.md; we append the task + diff + a strict JSON
contract and parse the judge's reply.
"""

import json
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

from harness.constants import JUDGE_TIMEOUT_SECONDS
from harness.types import CriticResult, PrSnapshot

_AGENTS_DIR = Path(__file__).parent / "agents"
_JSON_FENCE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def available_dimensions() -> list[str]:
    return sorted(p.stem for p in _AGENTS_DIR.glob("*.md"))


def _build_prompt(*, rubric: str, task_text: str, diff_text: str) -> str:
    return (
        f"{rubric}\n\n"
        f"## Task given to the coder\n{task_text}\n\n"
        f"## The PR diff to judge\n```diff\n{diff_text}\n```\n"
    )


def _extract_json(*, raw: str) -> dict[str, Any] | None:
    raw = raw.strip()
    for candidate in _json_candidates(raw=raw):
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _json_candidates(*, raw: str) -> list[str]:
    candidates: list[str] = [raw]
    candidates.extend(m.group(1) for m in _JSON_FENCE.finditer(raw))
    start, end = raw.find("{"), raw.rfind("}")
    if 0 <= start < end:
        candidates.append(raw[start : end + 1])
    return candidates


def _invoke_judge(*, judge_cmd: str, prompt: str) -> str:
    proc = subprocess.run(
        shlex.split(judge_cmd),
        input=prompt,
        text=True,
        capture_output=True,
        timeout=JUDGE_TIMEOUT_SECONDS,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"judge '{judge_cmd}' exited {proc.returncode}: {proc.stderr.strip()}")
    return proc.stdout


def _to_result(*, dimension: str, data: dict[str, Any]) -> CriticResult:
    score = max(0, min(100, int(data.get("score", 0))))
    rationale = str(data.get("rationale", "")).strip() or "(no rationale)"
    offending = tuple(str(o) for o in data.get("offending", []) if str(o).strip())
    return CriticResult(dimension=dimension, score=score, rationale=rationale, offending=offending)


def run_critic(
    *, dimension: str, snapshot: PrSnapshot, task_text: str, judge_cmd: str
) -> CriticResult:
    rubric_path = _AGENTS_DIR / f"{dimension}.md"
    if not rubric_path.exists():
        return CriticResult(dimension=dimension, score=0, rationale=f"unknown critic '{dimension}'")
    prompt = _build_prompt(
        rubric=rubric_path.read_text(encoding="utf-8"),
        task_text=task_text,
        diff_text=snapshot.diff_text,
    )
    try:
        raw = _invoke_judge(judge_cmd=judge_cmd, prompt=prompt)
    except (RuntimeError, subprocess.TimeoutExpired, ValueError) as exc:
        return CriticResult(dimension=dimension, score=0, rationale=f"JUDGE_ERROR: {exc}")
    data = _extract_json(raw=raw)
    if data is None:
        return CriticResult(dimension=dimension, score=0, rationale="JUDGE_ERROR: no JSON in reply")
    return _to_result(dimension=dimension, data=data)

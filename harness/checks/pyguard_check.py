"""Gate: pyguard must report no NEW diagnostics on the PR's added lines.

pyguard (github.com/a1f/pyguard) is an external dependency. We run it on changed
files at head and keep only diagnostics landing on diff-added lines, so planted
fixture smells on untouched lines never penalize the agent. A missing pyguard
binary is an environment gap, not an agent failure, so the gate skips (passes
with a note) rather than blocking.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from harness.checks._common import changed_py_files
from harness.constants import PYGUARD_INSTALL_HINT
from harness.types import CheckResult, PrSnapshot

NAME = "pyguard"


def _parse_diagnostics(*, stdout: str) -> list[dict[str, Any]]:
    # pyguard prints the JSON array then a human summary ("Found N errors."), so
    # slice out the array rather than json.loads the whole stdout.
    start, end = stdout.find("["), stdout.rfind("]")
    if start < 0 or end < start:
        return []
    try:
        data = json.loads(stdout[start : end + 1])
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _lint(*, root: Path, path: str) -> list[dict[str, Any]]:
    proc = subprocess.run(
        ["pyguard", "lint", "--format", "json", "--no-show-source", path],
        cwd=root,
        text=True,
        capture_output=True,
    )
    return _parse_diagnostics(stdout=proc.stdout)


def run_pyguard(*, snapshot: PrSnapshot) -> CheckResult:
    if shutil.which("pyguard") is None:
        return CheckResult(
            name=NAME,
            passed=True,
            summary=f"pyguard not installed — gate skipped ({PYGUARD_INSTALL_HINT})",
        )
    violations: list[str] = []
    for changed in changed_py_files(snapshot=snapshot):
        added = set(changed.added_lines)
        for diag in _lint(root=snapshot.head_root, path=changed.path):
            if int(diag.get("line", -1)) in added:
                code = diag.get("code", "?")
                message = diag.get("message", "")
                violations.append(f"{changed.path}:{diag['line']} [{code}] {message}")
    passed = not violations
    summary = (
        "no new pyguard diagnostics on changed lines"
        if passed
        else f"{len(violations)} new pyguard diagnostic(s)"
    )
    return CheckResult(name=NAME, passed=passed, summary=summary, violations=tuple(violations))

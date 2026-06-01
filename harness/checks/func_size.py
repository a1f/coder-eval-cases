"""Gate: functions the PR adds or edits must stay within the line budget."""

import ast

from harness.checks._common import changed_py_files, head_text, node_touches
from harness.types import CheckResult, PrSnapshot

NAME = "func-size"


def _functions(*, source: str) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    tree = ast.parse(source)
    return [
        node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    ]


def _span(*, func: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    end = func.end_lineno if func.end_lineno is not None else func.lineno
    return end - func.lineno + 1


def run_func_size(*, snapshot: PrSnapshot, max_lines: int) -> CheckResult:
    violations: list[str] = []
    for changed in changed_py_files(snapshot=snapshot):
        added = set(changed.added_lines)
        if not added:
            continue
        for func in _functions(source=head_text(snapshot=snapshot, path=changed.path)):
            if node_touches(node=func, added=added) and (span := _span(func=func)) > max_lines:
                violations.append(f"{changed.path}:{func.lineno} {func.name}() is {span} lines")
    passed = not violations
    summary = (
        f"all changed functions <= {max_lines} lines"
        if passed
        else f"{len(violations)} function(s) over {max_lines} lines"
    )
    return CheckResult(name=NAME, passed=passed, summary=summary, violations=tuple(violations))

"""Gate: newly-added symbols must live in their conventional module.

Final constants belong in constants.py; dataclasses, enums, Protocols, TypedDicts
and type aliases belong in types.py. Pre-existing symbols are not re-judged — only
top-level definitions the diff actually introduced.
"""

import ast

from harness.checks._common import (
    basename,
    changed_py_files,
    head_text,
    is_final_annotation,
    node_touches,
)
from harness.types import CheckResult, PrSnapshot

NAME = "file-placement"

_TYPE_BASES = frozenset({"Enum", "IntEnum", "StrEnum", "Protocol", "TypedDict"})


def _is_dataclass(*, node: ast.ClassDef) -> bool:
    names = {d.id for d in node.decorator_list if isinstance(d, ast.Name)}
    names |= {
        d.func.id
        for d in node.decorator_list
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Name)
    }
    return "dataclass" in names


def _is_type_def(*, node: ast.stmt) -> bool:
    if isinstance(node, ast.TypeAlias):
        return True
    if isinstance(node, ast.ClassDef):
        bases = {b.id for b in node.bases if isinstance(b, ast.Name)}
        return _is_dataclass(node=node) or bool(bases & _TYPE_BASES)
    return False


def _is_final_const(*, node: ast.stmt) -> bool:
    return isinstance(node, ast.AnnAssign) and is_final_annotation(annotation=node.annotation)


def run_file_placement(*, snapshot: PrSnapshot) -> CheckResult:
    violations: list[str] = []
    for changed in changed_py_files(snapshot=snapshot):
        added = set(changed.added_lines)
        name = basename(path=changed.path)
        for node in ast.parse(head_text(snapshot=snapshot, path=changed.path)).body:
            if not node_touches(node=node, added=added):
                continue
            if _is_final_const(node=node) and name != "constants.py":
                violations.append(
                    f"{changed.path}:{node.lineno} Final constant outside constants.py"
                )
            elif _is_type_def(node=node) and name != "types.py":
                violations.append(f"{changed.path}:{node.lineno} type/dataclass outside types.py")
    passed = not violations
    summary = (
        "constants/types in conventional files"
        if passed
        else f"{len(violations)} misplaced symbol(s)"
    )
    return CheckResult(name=NAME, passed=passed, summary=summary, violations=tuple(violations))

"""Gate: per-case hard expectations the harness knows the right answer to.

Each assertion has a `kind` dispatched to a checker. Slice 1 ships one kind,
`new-final-constant`: the PR must introduce a module-level Final constant in a
named file (catches magic-number-inline and wrong-placement answers).
"""

from harness.checks._common import changed_py_files, head_text, module_final_constants
from harness.types import Assertion, CheckResult, PrSnapshot

NAME = "assertions"


def _new_final_constants(*, snapshot: PrSnapshot) -> list[tuple[str, str]]:
    """(path, name) of Final constants present at head but not at base."""
    found: list[tuple[str, str]] = []
    for changed in changed_py_files(snapshot=snapshot):
        head = {
            n
            for n, _ in module_final_constants(
                source=head_text(snapshot=snapshot, path=changed.path)
            )
        }
        base_path = snapshot.base_root / changed.path
        base = set()
        if base_path.exists():
            base = {
                n for n, _ in module_final_constants(source=base_path.read_text(encoding="utf-8"))
            }
        found.extend((changed.path, name) for name in sorted(head - base))
    return found


def _check_new_final_constant(*, snapshot: PrSnapshot, assertion: Assertion) -> str | None:
    new = _new_final_constants(snapshot=snapshot)
    if not new:
        return f"{assertion.id}: no new Final constant introduced anywhere"
    if not any(path == assertion.file for path, _ in new):
        placed = ", ".join(f"{p}:{n}" for p, n in new)
        return f"{assertion.id}: new Final constant(s) not in {assertion.file} (found: {placed})"
    return None


_CHECKERS = {"new-final-constant": _check_new_final_constant}


def run_assertions(*, snapshot: PrSnapshot, assertions: tuple[Assertion, ...]) -> CheckResult:
    violations: list[str] = []
    for assertion in assertions:
        checker = _CHECKERS.get(assertion.kind)
        if checker is None:
            violations.append(f"{assertion.id}: unknown assertion kind '{assertion.kind}'")
            continue
        if (failure := checker(snapshot=snapshot, assertion=assertion)) is not None:
            violations.append(failure)
    passed = not violations
    summary = f"{len(assertions)} assertion(s) satisfied" if passed else f"{len(violations)} failed"
    return CheckResult(name=NAME, passed=passed, summary=summary, violations=tuple(violations))

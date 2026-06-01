"""Shared helpers for deterministic checks: changed-file selection and AST scans."""

import ast

from harness.types import ChangedFile, FileStatus, PrSnapshot


def changed_py_files(*, snapshot: PrSnapshot) -> list[ChangedFile]:
    """Python files present in the fixture at head that the diff touched.

    Files the PR changes outside the fixture subdir are not materialized under
    head_root, so we filter to ones that actually exist there rather than crash.
    """
    return [
        f
        for f in snapshot.diff.files
        if f.path.endswith(".py")
        and f.status is not FileStatus.DELETED
        and (snapshot.head_root / f.path).is_file()
    ]


def head_text(*, snapshot: PrSnapshot, path: str) -> str:
    return (snapshot.head_root / path).read_text(encoding="utf-8")


def basename(*, path: str) -> str:
    return path.rsplit("/", 1)[-1]


def node_touches(*, node: ast.stmt, added: set[int]) -> bool:
    """True if any line of the statement falls on a diff-added line."""
    end = node.end_lineno if node.end_lineno is not None else node.lineno
    return any(node.lineno <= line <= end for line in added)


def is_final_annotation(*, annotation: ast.expr | None) -> bool:
    if annotation is None:
        return False
    if isinstance(annotation, ast.Name):
        return annotation.id == "Final"
    if isinstance(annotation, ast.Subscript) and isinstance(annotation.value, ast.Name):
        return annotation.value.id == "Final"
    return False


def module_final_constants(*, source: str) -> list[tuple[str, int]]:
    """Module-level `NAME: Final[...] = ...` assignments as (name, lineno)."""
    tree = ast.parse(source)
    found: list[tuple[str, int]] = []
    for node in tree.body:
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and is_final_annotation(annotation=node.annotation)
        ):
            found.append((node.target.id, node.lineno))
    return found

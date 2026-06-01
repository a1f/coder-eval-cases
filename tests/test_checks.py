import shutil
from collections.abc import Mapping
from pathlib import Path

import pytest

from harness.checks.assertions import run_assertions
from harness.checks.file_placement import run_file_placement
from harness.checks.func_size import run_func_size
from harness.checks.pr_size import run_pr_size
from harness.checks.pyguard_check import _parse_diagnostics, run_pyguard
from harness.types import Assertion, ChangedFile, Diff, FileStatus, PrSnapshot


def _snapshot(
    *,
    tmp_path: Path,
    head: Mapping[str, tuple[str, tuple[int, ...]]],
    base: dict[str, str] | None = None,
) -> PrSnapshot:
    base = base or {}
    base_root = tmp_path / "base"
    head_root = tmp_path / "head"
    for path, content in base.items():
        target = base_root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    files: list[ChangedFile] = []
    for path, (content, added) in head.items():
        target = head_root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        status = FileStatus.MODIFIED if path in base else FileStatus.ADDED
        files.append(
            ChangedFile(
                path=path, status=status, added_lines=added, added_count=len(added), removed_count=0
            )
        )
    diff = Diff(
        files=tuple(files), added_total=sum(len(a) for _, a in head.values()), removed_total=0
    )
    return PrSnapshot(
        pr_ref="t",
        head_sha="t",
        base_root=base_root,
        head_root=head_root,
        diff=diff,
        diff_text="",
    )


def test_pr_size_within_band_passes() -> None:
    snap = _snapshot(tmp_path=Path("/tmp/x"), head={})
    # Build a churn of 12 via a dummy file.
    snap = PrSnapshot(
        pr_ref="t",
        head_sha="t",
        base_root=snap.base_root,
        head_root=snap.head_root,
        diff=Diff(files=(), added_total=12, removed_total=0),
        diff_text="",
    )
    assert run_pr_size(snapshot=snap, min_lines=1, max_lines=200).passed
    assert not run_pr_size(snapshot=snap, min_lines=50, max_lines=200).passed


def test_func_size_flags_long_changed_function(tmp_path: Path) -> None:
    body = "\n".join(f"    x{i} = {i}" for i in range(25))
    source = f"def big() -> None:\n{body}\n"
    added = tuple(range(1, 27))
    snap = _snapshot(tmp_path=tmp_path, head={"src/m.py": (source, added)})
    result = run_func_size(snapshot=snap, max_lines=20)
    assert not result.passed
    assert "big()" in result.violations[0]


def test_func_size_ignores_short_function(tmp_path: Path) -> None:
    snap = _snapshot(
        tmp_path=tmp_path, head={"src/m.py": ("def ok() -> int:\n    return 1\n", (1, 2))}
    )
    assert run_func_size(snapshot=snap, max_lines=20).passed


def test_file_placement_flags_final_outside_constants(tmp_path: Path) -> None:
    src = "from typing import Final\n\nMAX_KEYS: Final[int] = 10\n"
    snap = _snapshot(tmp_path=tmp_path, head={"src/store.py": (src, (3,))})
    assert not run_file_placement(snapshot=snap).passed


def test_file_placement_allows_final_in_constants(tmp_path: Path) -> None:
    src = "from typing import Final\n\nMAX_KEYS: Final[int] = 10\n"
    snap = _snapshot(tmp_path=tmp_path, head={"constants.py": (src, (3,))})
    assert run_file_placement(snapshot=snap).passed


def test_assertions_pass_when_new_final_in_named_file(tmp_path: Path) -> None:
    base = {"constants.py": "from typing import Final\n\nA: Final[int] = 1\n"}
    head = {
        "constants.py": (
            "from typing import Final\n\nA: Final[int] = 1\nMAX_KEYS: Final[int] = 10\n",
            (4,),
        )
    }
    snap = _snapshot(tmp_path=tmp_path, head=head, base=base)
    assertion = Assertion(id="cap", kind="new-final-constant", file="constants.py", detail="")
    assert run_assertions(snapshot=snap, assertions=(assertion,)).passed


def test_assertions_fail_when_no_new_constant(tmp_path: Path) -> None:
    snap = _snapshot(tmp_path=tmp_path, head={"store.py": ("LIMIT = 10\n", (1,))})
    assertion = Assertion(id="cap", kind="new-final-constant", file="constants.py", detail="")
    result = run_assertions(snapshot=snap, assertions=(assertion,))
    assert not result.passed
    assert "no new Final constant" in result.violations[0]


def test_assertions_fail_when_constant_misplaced(tmp_path: Path) -> None:
    head = {"store.py": ("from typing import Final\n\nMAX_KEYS: Final[int] = 10\n", (3,))}
    snap = _snapshot(tmp_path=tmp_path, head=head)
    assertion = Assertion(id="cap", kind="new-final-constant", file="constants.py", detail="")
    result = run_assertions(snapshot=snap, assertions=(assertion,))
    assert not result.passed
    assert "not in constants.py" in result.violations[0]


def test_checks_ignore_changed_files_outside_fixture(tmp_path: Path) -> None:
    # A real PR may touch .py files outside the fixture; those are not under
    # head_root, so checks must skip them rather than crash on FileNotFoundError.
    snap = _snapshot(tmp_path=tmp_path, head={"constants.py": ("X: int = 1\n", (1,))})
    phantom = ChangedFile(
        path="tools/outside.py",
        status=FileStatus.MODIFIED,
        added_lines=(1,),
        added_count=1,
        removed_count=0,
    )
    snap = PrSnapshot(
        pr_ref="t",
        head_sha="t",
        base_root=snap.base_root,
        head_root=snap.head_root,
        diff=Diff(files=(*snap.diff.files, phantom), added_total=2, removed_total=0),
        diff_text="",
    )
    assert run_file_placement(snapshot=snap).passed
    assert run_func_size(snapshot=snap, max_lines=20).passed


def test_parse_diagnostics_handles_trailing_summary() -> None:
    # pyguard appends "Found N errors." after the JSON array on stdout.
    stdout = (
        '[\n  {"line": 3, "code": "TYP001", "message": "x"}\n]\nFound 1 error.\nChecked 1 file.\n'
    )
    diags = _parse_diagnostics(stdout=stdout)
    assert len(diags) == 1
    assert diags[0]["code"] == "TYP001"


def test_parse_diagnostics_empty_array() -> None:
    assert _parse_diagnostics(stdout="[]\nNo issues found.\n") == []
    assert _parse_diagnostics(stdout="") == []


@pytest.mark.skipif(shutil.which("pyguard") is None, reason="pyguard not installed")
def test_pyguard_gate_fails_on_violation_in_added_line(tmp_path: Path) -> None:
    # A new function missing annotations on an added line must trip the gate.
    src = "def connect(host, port, timeout=30):\n    return (host, port)\n"
    snap = _snapshot(tmp_path=tmp_path, head={"src/m.py": (src, (1, 2))})
    result = run_pyguard(snapshot=snap)
    assert not result.passed
    assert result.violations


def test_pyguard_skips_cleanly_when_binary_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("harness.checks.pyguard_check.shutil.which", lambda _: None)
    snap = _snapshot(tmp_path=tmp_path, head={"src/m.py": ("x: int = 1\n", (1,))})
    result = run_pyguard(snapshot=snap)
    assert result.passed
    assert "not installed" in result.summary

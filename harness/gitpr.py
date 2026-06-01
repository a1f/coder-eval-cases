"""Turn a PR reference (GitHub URL or a local .diff file) into a PrSnapshot.

The harness scores the agent's *contribution*, so we materialize both the base
and head trees scoped to the fixture and parse the unified diff into added-line
sets that the deterministic checks attribute violations against.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

from harness.types import (
    ChangedFile,
    CiStatus,
    Diff,
    FileStatus,
    PrSnapshot,
)

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _strip_prefix(*, path: str, prefix: str) -> str:
    return path[len(prefix) :] if prefix and path.startswith(prefix) else path


def parse_diff(*, diff_text: str, path_prefix: str = "") -> Diff:
    """Parse a unified diff into per-file added-line sets and totals."""
    files: list[ChangedFile] = []
    old_path: str | None = None
    new_path: str | None = None
    added: list[int] = []
    added_count = 0
    removed_count = 0
    new_lineno = 0

    def flush() -> None:
        nonlocal added, added_count, removed_count
        if new_path is None and old_path is None:
            return
        deleted = new_path == "/dev/null"
        raw = old_path if deleted else new_path
        if raw is None:
            return
        status = _classify(old_path=old_path, new_path=new_path)
        files.append(
            ChangedFile(
                path=_strip_prefix(path=raw, prefix=path_prefix),
                status=status,
                added_lines=tuple(added),
                added_count=added_count,
                removed_count=removed_count,
            )
        )
        added, added_count, removed_count = [], 0, 0

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            flush()
            old_path = new_path = None
        elif line.startswith("--- "):
            old_path = _path_token(token=line[4:])
        elif line.startswith("+++ "):
            new_path = _path_token(token=line[4:])
        elif (hunk := _HUNK_RE.match(line)) is not None:
            new_lineno = int(hunk.group(1))
        elif line.startswith("+") and not line.startswith("+++"):
            added.append(new_lineno)
            added_count += 1
            new_lineno += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed_count += 1
        elif not line.startswith("\\"):
            new_lineno += 1
    flush()
    return Diff(
        files=tuple(files),
        added_total=sum(f.added_count for f in files),
        removed_total=sum(f.removed_count for f in files),
    )


def _path_token(*, token: str) -> str:
    token = token.strip().split("\t", 1)[0]
    if token in {"a", "b"}:
        return token
    if token.startswith(("a/", "b/")):
        return token[2:]
    return token


def _classify(*, old_path: str | None, new_path: str | None) -> FileStatus:
    if old_path == "/dev/null":
        return FileStatus.ADDED
    if new_path == "/dev/null":
        return FileStatus.DELETED
    return FileStatus.MODIFIED


def materialize_local(*, fixture_dir: Path, diff_path: Path, workdir: Path) -> PrSnapshot:
    """Build base/head trees by copying the fixture and git-applying a local diff."""
    base_root = workdir / "base"
    head_root = workdir / "head"
    shutil.copytree(fixture_dir, base_root)
    shutil.copytree(fixture_dir, head_root)
    diff_text = diff_path.read_text(encoding="utf-8")
    _git_apply(diff_text=diff_text, root=head_root)
    return PrSnapshot(
        pr_ref=str(diff_path),
        head_sha="local",
        base_root=base_root,
        head_root=head_root,
        diff=parse_diff(diff_text=diff_text),
        diff_text=diff_text,
    )


def _git_apply(*, diff_text: str, root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    proc = subprocess.run(
        ["git", "apply", "-p1", "--whitespace=nowarn", "-"],
        cwd=root,
        input=diff_text,
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git apply failed:\n{proc.stderr}")


def materialize_pr(*, pr_url: str, fixture_subdir: str, workdir: Path) -> PrSnapshot:
    """Clone the PR's repo at base and head, scoped to the fixture subdir."""
    fields = "headRefOid,baseRefName,headRepository,headRepositoryOwner"
    meta = json.loads(_gh(["pr", "view", pr_url, "--json", fields]))
    head_sha = str(meta["headRefOid"])
    base_ref = str(meta["baseRefName"])
    clone = workdir / "repo"
    _gh(["repo", "clone", _repo_slug(meta=meta), str(clone), "--", "-q"])
    subprocess.run(["git", "fetch", "-q", "origin", head_sha], cwd=clone, check=True)
    base_root = workdir / "base"
    head_root = workdir / "head"
    _checkout_subdir(clone=clone, ref=f"origin/{base_ref}", subdir=fixture_subdir, dest=base_root)
    _checkout_subdir(clone=clone, ref=head_sha, subdir=fixture_subdir, dest=head_root)
    diff_text = _gh(["pr", "diff", pr_url])
    return PrSnapshot(
        pr_ref=pr_url,
        head_sha=head_sha,
        base_root=base_root,
        head_root=head_root,
        diff=parse_diff(diff_text=diff_text, path_prefix=f"{fixture_subdir.rstrip('/')}/"),
        diff_text=diff_text,
    )


def _repo_slug(*, meta: dict[str, object]) -> str:
    owner = meta.get("headRepositoryOwner") or {}
    repo = meta.get("headRepository") or {}
    owner_login = owner["login"] if isinstance(owner, dict) else ""
    repo_name = repo["name"] if isinstance(repo, dict) else ""
    return f"{owner_login}/{repo_name}"


def _checkout_subdir(*, clone: Path, ref: str, subdir: str, dest: Path) -> None:
    subprocess.run(["git", "checkout", "-q", ref], cwd=clone, check=True)
    shutil.copytree(clone / subdir, dest)


def fetch_ci_status(*, pr_url: str) -> CiStatus:
    """Read PR CI rollup + mergeability via gh for --mode full."""
    fields = "mergeable,mergeStateStatus,statusCheckRollup"
    view = json.loads(_gh(["pr", "view", pr_url, "--json", fields]))
    rollup = view.get("statusCheckRollup") or []
    states = [str(c.get("conclusion") or c.get("state") or "") for c in rollup]
    green = bool(states) and all(s in {"SUCCESS", "NEUTRAL", "SKIPPED"} for s in states)
    mergeable = str(view.get("mergeable", "")) == "MERGEABLE"
    detail = f"checks={','.join(states) or 'none'} mergeable={view.get('mergeable')}"
    return CiStatus(checked=True, green=green, mergeable=mergeable, detail=detail)


def _gh(args: list[str]) -> str:
    proc = subprocess.run(["gh", *args], text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed:\n{proc.stderr}")
    return proc.stdout

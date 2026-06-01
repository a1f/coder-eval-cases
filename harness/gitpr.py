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
    files = tuple(
        f
        for chunk in _split_files(diff_text=diff_text)
        if (f := _parse_file(chunk=chunk, path_prefix=path_prefix)) is not None
    )
    return Diff(
        files=files,
        added_total=sum(f.added_count for f in files),
        removed_total=sum(f.removed_count for f in files),
    )


def _split_files(*, diff_text: str) -> list[list[str]]:
    """Split a multi-file diff into per-file line blocks at each `diff --git`."""
    lines = diff_text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("diff --git ")]
    if not starts:
        return [lines] if lines else []
    bounds = [*starts, len(lines)]
    return [lines[bounds[i] : bounds[i + 1]] for i in range(len(starts))]


def _parse_file(*, chunk: list[str], path_prefix: str) -> ChangedFile | None:
    old_path: str | None = None
    new_path: str | None = None
    added: list[int] = []
    removed_count = 0
    new_lineno = 0
    for line in chunk:
        if line.startswith("--- "):
            old_path = _path_token(token=line[4:])
        elif line.startswith("+++ "):
            new_path = _path_token(token=line[4:])
        elif (hunk := _HUNK_RE.match(line)) is not None:
            new_lineno = int(hunk.group(1))
        elif line.startswith("+") and not line.startswith("+++"):
            added.append(new_lineno)
            new_lineno += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed_count += 1
        elif line.startswith(" "):
            new_lineno += 1
    return _build_changed_file(
        old_path=old_path, new_path=new_path, added=added, removed=removed_count, prefix=path_prefix
    )


def _build_changed_file(
    *, old_path: str | None, new_path: str | None, added: list[int], removed: int, prefix: str
) -> ChangedFile | None:
    if old_path is None and new_path is None:
        return None
    raw = old_path if new_path == "/dev/null" else new_path
    if raw is None:
        return None
    return ChangedFile(
        path=_strip_prefix(path=raw, prefix=prefix),
        status=_classify(old_path=old_path, new_path=new_path),
        added_lines=tuple(added),
        added_count=len(added),
        removed_count=removed,
    )


def _path_token(*, token: str) -> str:
    token = token.strip().split("\t", 1)[0]
    # A bare "a"/"b" is the git diff prefix with no path (diff.noprefix off); keep
    # it rather than stripping a real file literally named "a" or "b" to "".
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
    meta = json.loads(_gh(args=["pr", "view", pr_url, "--json", fields]))
    head_sha = str(meta["headRefOid"])
    base_ref = str(meta["baseRefName"])
    clone = workdir / "repo"
    _gh(args=["repo", "clone", _repo_slug(meta=meta), str(clone), "--", "-q"])
    subprocess.run(["git", "fetch", "-q", "origin", head_sha], cwd=clone, check=True)
    base_root = workdir / "base"
    head_root = workdir / "head"
    _checkout_subdir(clone=clone, ref=f"origin/{base_ref}", subdir=fixture_subdir, dest=base_root)
    _checkout_subdir(clone=clone, ref=head_sha, subdir=fixture_subdir, dest=head_root)
    diff_text = _gh(args=["pr", "diff", pr_url])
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
    view = json.loads(_gh(args=["pr", "view", pr_url, "--json", fields]))
    rollup = view.get("statusCheckRollup") or []
    states = [str(c.get("conclusion") or c.get("state") or "") for c in rollup]
    green = bool(states) and all(s in {"SUCCESS", "NEUTRAL", "SKIPPED"} for s in states)
    mergeable = str(view.get("mergeable", "")) == "MERGEABLE"
    detail = f"checks={','.join(states) or 'none'} mergeable={view.get('mergeable')}"
    return CiStatus(checked=True, green=green, mergeable=mergeable, detail=detail)


def _gh(*, args: list[str]) -> str:
    proc = subprocess.run(["gh", *args], text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed:\n{proc.stderr}")
    return proc.stdout

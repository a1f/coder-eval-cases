"""Load a case folder (case.yaml + task.md) into a CaseSpec."""

from pathlib import Path
from typing import Any

import yaml

from harness.types import Assertion, CaseSpec


def _assertions(*, raw: list[dict[str, Any]]) -> tuple[Assertion, ...]:
    return tuple(
        Assertion(
            id=str(item["id"]),
            kind=str(item["kind"]),
            file=str(item.get("file", "")),
            detail=str(item.get("detail", "")),
        )
        for item in raw
    )


def load_case(*, cases_root: Path, case_id: str) -> CaseSpec:
    """Read cases/<id>/case.yaml + task.md; raises if the case is missing."""
    case_dir = cases_root / case_id
    spec_path = case_dir / "case.yaml"
    if not spec_path.exists():
        raise FileNotFoundError(f"no case.yaml at {spec_path}")
    data: dict[str, Any] = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
    pr_size = data.get("pr_size", {}) or {}
    return CaseSpec(
        case_id=case_id,
        fixture=str(data["fixture"]),
        kind=str(data.get("kind", "")),
        pr_size_min=int(pr_size.get("min", 0)),
        pr_size_max=int(pr_size.get("max", 10_000)),
        checks=tuple(str(c) for c in data.get("checks", [])),
        critics=tuple(str(c) for c in data.get("critics", [])),
        assertions=_assertions(raw=data.get("assertions", []) or []),
        task_text=(case_dir / "task.md").read_text(encoding="utf-8"),
    )

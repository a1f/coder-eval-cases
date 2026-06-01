"""CLI entrypoint: score a coder agent's PR against an eval case.

eval.py <PR-url-or-local.diff> <case-id> [--mode code|full]
        [--judge-cmd "claude -p"] [--threshold 70] [--no-json]
"""

import argparse
import sys
from pathlib import Path

from harness.constants import DEFAULT_CRITIC_THRESHOLD, DEFAULT_JUDGE_CMD, RESULTS_ROOT
from harness.report import render_stdout, write_json
from harness.runner import run_eval
from harness.types import Mode, Verdict

_REPO_ROOT = Path(__file__).resolve().parent


def _parse_args(*, argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Score a coder agent's PR against an eval case.")
    parser.add_argument("pr_ref", help="GitHub PR URL/number, or a path to a local .diff file")
    parser.add_argument(
        "case_id", help="case folder under python/cases/, e.g. 02-add-config-constant"
    )
    parser.add_argument("--mode", choices=[m.value for m in Mode], default=Mode.CODE.value)
    parser.add_argument("--judge-cmd", default=DEFAULT_JUDGE_CMD, help="headless judge CLI")
    parser.add_argument("--threshold", type=int, default=DEFAULT_CRITIC_THRESHOLD)
    parser.add_argument("--no-json", action="store_true", help="skip writing the results artifact")
    return parser.parse_args(argv)


def main(*, argv: list[str]) -> int:
    args = _parse_args(argv=argv)
    result = run_eval(
        repo_root=_REPO_ROOT,
        case_id=args.case_id,
        pr_ref=args.pr_ref,
        mode=Mode(args.mode),
        judge_cmd=args.judge_cmd,
        threshold=args.threshold,
    )
    print(render_stdout(result=result))
    if not args.no_json:
        out = write_json(result=result, results_root=_REPO_ROOT / RESULTS_ROOT)
        print(f"\nwrote {out}")
    return 0 if result.verdict is Verdict.PASS else 1


if __name__ == "__main__":
    raise SystemExit(main(argv=sys.argv[1:]))

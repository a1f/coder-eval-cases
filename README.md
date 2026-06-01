# coder-eval-cases

A measurement harness that scores a **black-box coder agent's pull request**
against Python style and architecture rules. We never merge the PR — the agent's
goal is a green, ready-to-merge PR, and this repo grades how well it got there.

## The loop

1. A fixture (a small, deliberately-imperfect Python project) lives under
   `python/fixtures/`. A case (`python/cases/<id>/`) gives the agent a task —
   **what** to do, never **how**.
2. Your coder agent works against the fixture and opens a real PR (fork or
   branch this repo). The PR is the required artifact.
3. You run the harness against that PR:

   ```bash
   python eval.py <PR-url-or-local.diff> <case-id> [--mode code|full]
   ```

4. The harness prints a verdict and writes `results/<case>/<sha>.json`. Nothing
   is merged.

## What it scores — three layers

| Layer | When | Result |
|-------|------|--------|
| **Fixture CI** — `ruff` + `mypy --strict` + `pytest` on the PR (GitHub Actions) | `--mode full` only | the "ready-to-merge" realness signal, read via `gh` |
| **Deterministic gates** — pyguard, func-size, file-placement, pr-size, per-case assertions | always | hard pass/fail |
| **Critics** — independent judge agent (SOLID, comments, reuse, …) | always | 0–100 score + rationale |

**Verdict = PASS** when every gate is green **and** the critic average ≥ threshold
**and** (in `--mode full`) CI is green and mergeable. Gates judge only the
*diff's added lines*, so planted fixture smells never penalize the agent.

## Setup

```bash
uv venv && uv pip install -e ".[dev]"
uv tool install git+https://github.com/a1f/pyguard   # optional; gate skips cleanly if absent
```

The critic judge is whatever headless CLI you choose (`--judge-cmd`), default
`claude -p` (uses your Claude subscription). Swap it for `codex exec`, etc.
Critics run **locally**, never in CI, so no API key lives in the repo.

## Usage

```bash
# Code-only (no CI wait): deterministic gates + critics
python eval.py https://github.com/you/coder-eval-cases/pull/7 02-add-config-constant

# Full: also require the PR's fixture CI to be green + mergeable
python eval.py https://github.com/you/coder-eval-cases/pull/7 02-add-config-constant --mode full

# Score a local diff offline (used for validating the harness itself)
python eval.py python/cases/02-add-config-constant/_validation/good.diff 02-add-config-constant \
  --judge-cmd "claude -p" --threshold 70
```

Exit code is `0` on PASS, `1` on FAIL.

## Layout

```
eval.py                     # CLI entrypoint
harness/                    # language-agnostic engine
  types.py constants.py     # result/snapshot model + defaults
  gitpr.py                  # PR-url or local .diff -> base/head trees + parsed diff
  case.py runner.py report.py
  checks/                   # deterministic gates
  critics/                  # judge runner + agents/<dimension>.md rubrics
python/                     # language-scoped content (rust/, typescript/ later)
  fixtures/redis/           # "build your own Redis" fixture + its own gates + AGENTS.md
  cases/02-add-config-constant/   # task.md + case.yaml + _validation/
.github/workflows/          # ci.yml (harness) + fixture-ci.yml (realness signal)
results/                    # local JSON artifacts (gitignored)
```

## Case schema

`python/cases/<id>/case.yaml`:

```yaml
fixture: redis                 # folder under python/fixtures/
kind: add-feature              # add-feature | refactor | new-code | improve
pr_size: {min: 1, max: 200}
checks:  [pyguard, func-size, file-placement, pr-size, assertions]   # deterministic
critics: [comments]            # agent-scored dimensions (harness/critics/agents/*.md)
assertions:                    # optional hard checks the harness knows the answer to
  - id: capacity-constant-final-in-constants
    kind: new-final-constant   # see harness/checks/assertions.py
    file: src/redis_lite/constants.py
    detail: must be Final[T] in constants.py, not a magic number
```

`python/cases/<id>/task.md` is the prompt handed to the agent (WHAT, not HOW).

## Adding a case

1. Pick or add a fixture under `python/fixtures/`.
2. Create `python/cases/<id>/` with `task.md` and `case.yaml`.
3. (Recommended) Add `_validation/good.diff` and `_validation/bad.diff` and a
   test mirroring `tests/test_validation_case02.py` so the harness provably
   distinguishes a correct answer from a wrong one.

## Status

Slice 1 (this repo): full pipeline proven end-to-end on `02-add-config-constant`
with one critic (`comments`). See `docs/pyguard-gaps.md` for rules pending in
pyguard. Next: more critics, then cases 01 + 03–10 (incl. LeetCode-style
`new-code`).

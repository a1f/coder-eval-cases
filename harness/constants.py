"""Harness-wide defaults; override-able via CLI flags or env where noted."""

from typing import Final

DEFAULT_JUDGE_CMD: Final[str] = "claude -p"
DEFAULT_CRITIC_THRESHOLD: Final[int] = 70

MAX_FUNCTION_LINES: Final[int] = 20

# pyguard is an external dependency; we shell out to its CLI.
PYGUARD_INSTALL_HINT: Final[str] = "uv tool install git+https://github.com/a1f/pyguard"

FIXTURES_ROOT: Final[str] = "python/fixtures"
CASES_ROOT: Final[str] = "python/cases"
RESULTS_ROOT: Final[str] = "results"

JUDGE_TIMEOUT_SECONDS: Final[int] = 300

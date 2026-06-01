# redis_lite coding rules

These rules are graded. Follow them for every change you make to redis_lite.

## Typing
- Type-hint every parameter and return value, including `-> None`.
- Use modern syntax: `str | None`, `list[str]`, `tuple[str, ...]`, `type X = ...`
  aliases. Do not use `Optional[...]`, `List[...]`, `Dict[...]`, or `Union[...]`.
- Code must pass `mypy --strict` with no `# type: ignore` and no loosening of config.
- Do not use `typing.TYPE_CHECKING` blocks; import types normally at module top.

## Imports
- All imports at the top of the file, using full package paths
  (`from redis_lite.store import KeyValueStore`).
- No imports inside functions or methods.

## Structure & files
- `__init__.py` files stay EMPTY.
- Put value/data types, dataclasses, and enums in `types.py`.
- Put configuration constants in `constants.py`, each annotated `Final[T]`.
- Keep the project exception hierarchy in `exceptions.py` under `RedisLiteError`.
- Protocol encode/decode stay pure functions; the store stays the only stateful class.

## Functions & methods
- Functions under ~20 lines, single responsibility; prefer early returns.
- After any positional args, force keyword-only args with `*`.
- No mutable default arguments (no `=[]`, `={}`); use `None` and build inside.
- Return a frozen dataclass, not a bare tuple, when returning multiple named values.
  (A homogeneous sequence such as `tuple[str, ...]` is fine.)
- Use `@staticmethod` for methods that do not touch `self`.

## Data structures
- Prefer a plain `dict` over `collections.defaultdict` unless defaulting is core.
- Use frozen dataclasses (`frozen=True, slots=True`) for immutable records.

## Comments & docs
- Docstrings and comments explain WHY, not WHAT. Skip narrating obvious code.

## Tests
- Use `pytest`. Add or update tests for every behavioural change.
- Import the package as `from redis_lite import ...` / `from redis_lite.<mod> import ...`.

## Gates (must pass)
- `ruff check src tests`
- `ruff format --check src tests`
- `mypy --strict src`
- `pytest tests`

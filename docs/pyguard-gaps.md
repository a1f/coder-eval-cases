# pyguard coverage gaps

The deterministic layer delegates Python style enforcement to
[`a1f/pyguard`](https://github.com/a1f/pyguard). Some house rules from
`python-coding-rules` are not yet expressible in pyguard, so the harness either
implements them itself (file-placement, func-size) or leaves them for critics.
Each gap below is a candidate issue to file against `a1f/pyguard`; once pyguard
covers it, the harness can drop its local stand-in.

| Rule | Today | pyguard issue to file |
|------|-------|-----------------------|
| `Final[T]` constants must live in `constants.py` | harness `file-placement` check | placement rule: Final outside constants.py |
| Dataclasses / enums / Protocols / TypedDicts / type aliases must live in `types.py` | harness `file-placement` check | placement rule: type defs outside types.py |
| `__init__.py` must be empty | not enforced | rule: non-empty `__init__.py` |
| No `if TYPE_CHECKING:` guards | not enforced (IMP001 covers in-function imports only) | rule: ban TYPE_CHECKING blocks |
| Stateless methods must be `@staticmethod` | left to critics | rule: method that never touches `self` |
| `defaultdict` results converted to `dict` before returning | left to critics | rule: returning a `defaultdict` |
| Mutable default arguments | ruff `B006` | (covered by ruff) |

Already covered by pyguard and used as-is: TYP001/002/003 (annotations),
TYP010 (legacy typing), KW001 (keyword-only), RET001 (heterogeneous tuple
returns), IMP001 (in-function imports).

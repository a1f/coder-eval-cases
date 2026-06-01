"""Command dispatch for redis_lite.

`dispatch` maps a parsed `Command` to a reply `Value`, validating arity and
delegating state changes to the `KeyValueStore`.
"""

from redis_lite.constants import OK_RESPONSE, PONG_RESPONSE
from redis_lite.exceptions import UnknownCommandError, WrongArgCountError
from redis_lite.store import KeyValueStore
from redis_lite.types import Command, Reply, SimpleString


def dispatch(*, store: KeyValueStore, command: Command) -> Reply:
    """Route `command` to its handler and return the reply value."""
    name = command.name.upper()
    args = command.args
    if name == "PING":
        return SimpleString(PONG_RESPONSE)
    if name == "GET":
        _require(name=name, args=args, count=1)
        return store.get(key=args[0])
    if name == "SET":
        _require(name=name, args=args, count=2)
        store.set(key=args[0], value=args[1])
        return SimpleString(OK_RESPONSE)
    if name == "DEL":
        _require(name=name, args=args, count=1)
        return int(store.delete(key=args[0]))
    if name == "EXISTS":
        _require(name=name, args=args, count=1)
        return int(store.exists(key=args[0]))
    if name == "INCR":
        _require(name=name, args=args, count=1)
        return store.incr(key=args[0])
    if name == "EXPIRE":
        _require(name=name, args=args, count=2)
        return int(store.set_expiry(key=args[0], seconds=_to_int(args[1])))
    if name == "TTL":
        _require(name=name, args=args, count=1)
        return store.ttl(key=args[0])
    if name == "KEYS":
        _require(name=name, args=args, count=1)
        return store.keys(pattern=args[0])
    raise UnknownCommandError(f"unknown command '{command.name}'")


def _require(*, name: str, args: tuple[str, ...], count: int) -> None:
    if len(args) != count:
        raise WrongArgCountError(f"wrong number of arguments for '{name}'")


def _to_int(text: str) -> int:
    try:
        return int(text)
    except ValueError as exc:
        raise WrongArgCountError("value is not an integer or out of range") from exc

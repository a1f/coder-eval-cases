import pytest

from redis_lite.commands import dispatch
from redis_lite.exceptions import UnknownCommandError, WrongArgCountError
from redis_lite.store import KeyValueStore
from redis_lite.types import Command, SimpleString


@pytest.fixture
def store() -> KeyValueStore:
    return KeyValueStore()


def _run(store: KeyValueStore, name: str, *args: str) -> object:
    return dispatch(store=store, command=Command(name=name, args=args))


def test_ping(store: KeyValueStore) -> None:
    assert _run(store, "PING") == SimpleString("PONG")


def test_set_then_get(store: KeyValueStore) -> None:
    assert _run(store, "SET", "k", "v") == SimpleString("OK")
    assert _run(store, "GET", "k") == "v"


def test_get_missing_returns_nil(store: KeyValueStore) -> None:
    assert _run(store, "GET", "absent") is None


def test_del_returns_count(store: KeyValueStore) -> None:
    _run(store, "SET", "k", "v")
    assert _run(store, "DEL", "k") == 1
    assert _run(store, "DEL", "k") == 0


def test_exists(store: KeyValueStore) -> None:
    _run(store, "SET", "k", "v")
    assert _run(store, "EXISTS", "k") == 1
    assert _run(store, "EXISTS", "nope") == 0


def test_incr(store: KeyValueStore) -> None:
    assert _run(store, "INCR", "c") == 1
    assert _run(store, "INCR", "c") == 2


def test_expire_and_ttl(store: KeyValueStore) -> None:
    _run(store, "SET", "k", "v")
    assert _run(store, "EXPIRE", "k", "100") == 1
    ttl = _run(store, "TTL", "k")
    assert isinstance(ttl, int) and 0 < ttl <= 100


def test_keys_pattern(store: KeyValueStore) -> None:
    _run(store, "SET", "user:1", "a")
    _run(store, "SET", "post:1", "b")
    assert _run(store, "KEYS", "user:*") == ("user:1",)


def test_case_insensitive_command(store: KeyValueStore) -> None:
    assert _run(store, "set", "k", "v") == SimpleString("OK")


def test_unknown_command_raises(store: KeyValueStore) -> None:
    with pytest.raises(UnknownCommandError):
        _run(store, "FLUSHALL")


def test_wrong_arg_count_raises(store: KeyValueStore) -> None:
    with pytest.raises(WrongArgCountError):
        _run(store, "GET")


def test_expire_non_integer_raises(store: KeyValueStore) -> None:
    _run(store, "SET", "k", "v")
    with pytest.raises(WrongArgCountError):
        _run(store, "EXPIRE", "k", "soon")

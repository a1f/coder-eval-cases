import pytest

from redis_lite.exceptions import NotAnIntegerError
from redis_lite.store import KeyValueStore


@pytest.fixture
def store() -> KeyValueStore:
    return KeyValueStore()


def test_set_and_get(store: KeyValueStore) -> None:
    store.set(key="name", value="redis")
    assert store.get(key="name") == "redis"


def test_get_missing_returns_none(store: KeyValueStore) -> None:
    assert store.get(key="absent") is None


def test_delete_existing(store: KeyValueStore) -> None:
    store.set(key="k", value="v")
    assert store.delete(key="k") is True
    assert store.get(key="k") is None


def test_delete_missing_returns_false(store: KeyValueStore) -> None:
    assert store.delete(key="ghost") is False


def test_exists(store: KeyValueStore) -> None:
    store.set(key="k", value="v")
    assert store.exists(key="k") is True
    assert store.exists(key="other") is False


def test_incr_from_missing(store: KeyValueStore) -> None:
    assert store.incr(key="counter") == 1
    assert store.incr(key="counter") == 2


def test_incr_on_non_integer_raises(store: KeyValueStore) -> None:
    store.set(key="k", value="abc")
    with pytest.raises(NotAnIntegerError):
        store.incr(key="k")


def test_ttl_states(store: KeyValueStore) -> None:
    assert store.ttl(key="missing") == -2
    store.set(key="k", value="v")
    assert store.ttl(key="k") == -1
    assert store.set_expiry(key="k", seconds=100) is True
    assert 0 < store.ttl(key="k") <= 100


def test_set_expiry_on_missing(store: KeyValueStore) -> None:
    assert store.set_expiry(key="nope", seconds=10) is False


def test_expired_key_is_evicted(store: KeyValueStore) -> None:
    store.set(key="k", value="v")
    store.set_expiry(key="k", seconds=-1)
    assert store.get(key="k") is None
    assert store.ttl(key="k") == -2


def test_set_clears_prior_expiry(store: KeyValueStore) -> None:
    store.set(key="k", value="v")
    store.set_expiry(key="k", seconds=50)
    store.set(key="k", value="new")
    assert store.ttl(key="k") == -1


def test_keys_without_pattern(store: KeyValueStore) -> None:
    store.set(key="a", value="1")
    store.set(key="b", value="2")
    assert set(store.keys()) == {"a", "b"}


def test_keys_glob_pattern(store: KeyValueStore) -> None:
    store.set(key="user:1", value="x")
    store.set(key="user:2", value="y")
    store.set(key="session:1", value="z")
    assert set(store.keys(pattern="user:*")) == {"user:1", "user:2"}


def test_keys_excludes_expired(store: KeyValueStore) -> None:
    store.set(key="live", value="1")
    store.set(key="dead", value="2")
    store.set_expiry(key="dead", seconds=-1)
    assert store.keys() == ("live",)

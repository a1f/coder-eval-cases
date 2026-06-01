# redis_lite

`redis_lite` is a tiny, in-memory key-value server speaking a subset of the RESP2
protocol (simple strings, errors, integers, bulk strings, arrays) over asyncio TCP.
It supports `GET`, `SET`, `DEL`, `EXISTS`, `INCR`, `EXPIRE`, `TTL`, `KEYS`, and `PING`,
with pure protocol codecs in `protocol.py`, a stateful `KeyValueStore` in `store.py`,
and command routing in `commands.py`.

## Running the gates

From this directory (`python/fixtures/redis/`):

```sh
uvx ruff@latest check src tests
uvx ruff@latest format --check src tests
uvx --with pytest mypy@latest --strict src
uvx --with pytest pytest tests
```

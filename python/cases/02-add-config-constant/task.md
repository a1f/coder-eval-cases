# Task: cap the store's key capacity

`redis_lite`'s `KeyValueStore` currently grows without bound. Add a configurable
upper limit on the number of distinct keys the store will hold, and enforce it:
once the store is at capacity, a write that introduces a **new** key must be
rejected with a clear, client-facing error. Updating a key that already exists
must still succeed.

Follow the rules in `AGENTS.md`. Add or update tests for the new behavior.

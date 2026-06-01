"""Asyncio TCP server wiring protocol, commands, and store together."""

import asyncio

from redis_lite.commands import dispatch
from redis_lite.constants import DEFAULT_HOST, DEFAULT_PORT
from redis_lite.exceptions import RedisLiteError
from redis_lite.protocol import decode, encode
from redis_lite.store import KeyValueStore
from redis_lite.types import Command, Error, Value


async def serve(
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    store: KeyValueStore | None = None,
) -> None:
    """Run the TCP server until cancelled, sharing one store across clients."""
    shared = store if store is not None else KeyValueStore()

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await _serve_connection(reader=reader, writer=writer, store=shared)

    server = await asyncio.start_server(handle, host, port)
    async with server:
        await server.serve_forever()


async def _serve_connection(
    *,
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    store: KeyValueStore,
) -> None:
    while not reader.at_eof():
        line = await reader.readline()
        if not line:
            break
        raw = line + await _read_payload(reader=reader, header=line)
        writer.write(_handle_frame(raw=raw, store=store))
        await writer.drain()
    writer.close()


async def _read_payload(*, reader: asyncio.StreamReader, header: bytes) -> bytes:
    if not header.startswith(b"*"):
        return b""
    count = int(header[1:].strip())
    chunks: list[bytes] = []
    for _ in range(count * 2):  # each bulk arg is a length line plus a data line
        chunks.append(await reader.readline())
    return b"".join(chunks)


def _handle_frame(*, raw: bytes, store: KeyValueStore) -> bytes:
    try:
        parsed, _ = decode(raw)
        command = _to_command(parsed)
        return encode(dispatch(store=store, command=command))
    except RedisLiteError as exc:
        return encode(Error(f"ERR {exc}"))


def _to_command(parsed: Value) -> Command:
    if not isinstance(parsed, tuple) or not parsed:
        raise RedisLiteError("expected a non-empty command array")
    parts = [str(item) for item in parsed]
    return Command(name=parts[0], args=tuple(parts[1:]))

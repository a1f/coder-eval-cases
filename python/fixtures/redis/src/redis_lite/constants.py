"""Tunable defaults and fixed protocol tokens for redis_lite."""

from typing import Final

DEFAULT_HOST: Final[str] = "127.0.0.1"
DEFAULT_PORT: Final[int] = 6379

CRLF: Final[bytes] = b"\r\n"
ENCODING: Final[str] = "utf-8"

OK_RESPONSE: Final[str] = "OK"
PONG_RESPONSE: Final[str] = "PONG"
NIL_BULK: Final[bytes] = b"$-1\r\n"

# Upper bound on a single inbound request frame, guarding against unbounded reads.
MAX_FRAME_BYTES: Final[int] = 512 * 1024 * 1024

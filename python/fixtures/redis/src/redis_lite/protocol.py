"""Pure RESP2 encode/decode helpers.

`decode` returns the parsed value plus the number of bytes consumed, so a caller
can detect partial frames and keep buffering. `encode` is the inverse for the
reply types redis_lite emits.
"""

from redis_lite.constants import CRLF, ENCODING, NIL_BULK
from redis_lite.exceptions import ProtocolError
from redis_lite.types import Error, Reply, SimpleString, Value


def encode(value: Reply) -> bytes:
    """Serialise a reply value into RESP2 wire bytes."""
    if isinstance(value, SimpleString):
        return b"+" + value.text.encode(ENCODING) + CRLF
    if isinstance(value, Error):
        return b"-" + value.message.encode(ENCODING) + CRLF
    if value is None:
        return NIL_BULK
    if isinstance(value, bool):  # guard: bool is an int subclass
        raise ProtocolError("cannot encode bool as RESP value")
    if isinstance(value, int):
        return b":" + str(value).encode(ENCODING) + CRLF
    if isinstance(value, str):
        return _encode_bulk(value)
    return _encode_array(value)


def _encode_bulk(text: str) -> bytes:
    body = text.encode(ENCODING)
    return b"$" + str(len(body)).encode(ENCODING) + CRLF + body + CRLF


def _encode_array(items: tuple[Value, ...]) -> bytes:
    header = b"*" + str(len(items)).encode(ENCODING) + CRLF
    return header + b"".join(encode(item) for item in items)


def decode(data: bytes, *, offset: int = 0) -> tuple[Value, int]:
    """Parse one RESP2 value starting at `offset`; return (value, new_offset)."""
    if offset >= len(data):
        raise ProtocolError("empty RESP frame")
    prefix = data[offset : offset + 1]
    if prefix == b"+":
        return _read_line(data, offset + 1)
    if prefix == b"-":
        text, end = _read_line(data, offset + 1)
        return text, end
    if prefix == b":":
        return _decode_integer(data, offset + 1)
    if prefix == b"$":
        return _decode_bulk(data, offset + 1)
    if prefix == b"*":
        return _decode_array(data, offset + 1)
    raise ProtocolError(f"unknown RESP type byte: {prefix!r}")


def _read_line(data: bytes, start: int) -> tuple[str, int]:
    end = data.find(CRLF, start)
    if end == -1:
        raise ProtocolError("unterminated RESP line")
    return data[start:end].decode(ENCODING), end + len(CRLF)


def _decode_integer(data: bytes, start: int) -> tuple[int, int]:
    text, end = _read_line(data, start)
    try:
        return int(text), end
    except ValueError as exc:
        raise ProtocolError(f"invalid integer: {text!r}") from exc


def _decode_bulk(data: bytes, start: int) -> tuple[Value, int]:
    length_text, body_start = _read_line(data, start)
    length = int(length_text)
    if length == -1:
        return None, body_start
    body_end = body_start + length
    if data[body_end : body_end + len(CRLF)] != CRLF:
        raise ProtocolError("bulk string missing trailing CRLF")
    return data[body_start:body_end].decode(ENCODING), body_end + len(CRLF)


def _decode_array(data: bytes, start: int) -> tuple[Value, int]:
    count_text, cursor = _read_line(data, start)
    count = int(count_text)
    if count == -1:
        return None, cursor
    items: list[Value] = []
    for _ in range(count):
        item, cursor = decode(data, offset=cursor)
        items.append(item)
    return tuple(items), cursor

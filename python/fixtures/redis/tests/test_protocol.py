import pytest

from redis_lite.exceptions import ProtocolError
from redis_lite.protocol import decode, encode
from redis_lite.types import Error, SimpleString, Value


def test_encode_simple_string() -> None:
    assert encode(SimpleString("OK")) == b"+OK\r\n"


def test_encode_error() -> None:
    assert encode(Error("ERR boom")) == b"-ERR boom\r\n"


def test_encode_integer() -> None:
    assert encode(42) == b":42\r\n"


def test_encode_nil() -> None:
    assert encode(None) == b"$-1\r\n"


def test_encode_bulk_string() -> None:
    assert encode("foo") == b"$3\r\nfoo\r\n"


def test_encode_array() -> None:
    assert encode(("a", "bb")) == b"*2\r\n$1\r\na\r\n$2\r\nbb\r\n"


def test_encode_bool_rejected() -> None:
    with pytest.raises(ProtocolError):
        encode(True)


@pytest.mark.parametrize(
    ("wire", "expected"),
    [
        (b"+OK\r\n", "OK"),
        (b":7\r\n", 7),
        (b"$3\r\nfoo\r\n", "foo"),
        (b"$-1\r\n", None),
    ],
)
def test_decode_scalars(wire: bytes, expected: Value) -> None:
    value, consumed = decode(wire)
    assert value == expected
    assert consumed == len(wire)


def test_decode_array_of_bulk_strings() -> None:
    value, consumed = decode(b"*2\r\n$3\r\nSET\r\n$1\r\nx\r\n")
    assert value == ("SET", "x")
    assert consumed == 20


def test_decode_roundtrip_array() -> None:
    original: Value = ("GET", "key")
    value, _ = decode(encode(original))
    assert value == original


def test_decode_unterminated_line_raises() -> None:
    with pytest.raises(ProtocolError):
        decode(b"+OK")


def test_decode_unknown_prefix_raises() -> None:
    with pytest.raises(ProtocolError):
        decode(b"?nope\r\n")

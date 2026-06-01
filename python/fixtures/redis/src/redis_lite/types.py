"""RESP2 value model and parsed command representation."""

from dataclasses import dataclass
from enum import Enum

# A decoded RESP value. Bulk strings and simple strings both surface as `str`;
# nil bulk strings surface as `None`. Integers are `int`, arrays are tuples.
type Value = str | int | None | tuple["Value", ...]


class ReplyKind(Enum):
    """How a string `Value` should be re-encoded on the wire."""

    SIMPLE = "simple"
    BULK = "bulk"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class SimpleString:
    """A RESP simple string, e.g. ``+OK\\r\\n``."""

    text: str


@dataclass(frozen=True, slots=True)
class Error:
    """A RESP error reply, e.g. ``-ERR unknown command\\r\\n``."""

    message: str


@dataclass(frozen=True, slots=True)
class Command:
    """A client request parsed from a RESP array of bulk strings."""

    name: str
    args: tuple[str, ...]


# A value a command handler may return: a raw RESP value or a typed reply wrapper.
type Reply = Value | SimpleString | Error

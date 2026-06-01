"""Exception hierarchy for redis_lite.

These map cleanly onto RESP error replies, so the server can translate any
``RedisLiteError`` into a ``-ERR ...`` line without special-casing each type.
"""


class RedisLiteError(Exception):
    """Base class for all recoverable, client-facing redis_lite errors."""


class ProtocolError(RedisLiteError):
    """Raised when inbound bytes are not well-formed RESP2."""


class UnknownCommandError(RedisLiteError):
    """Raised when a command name has no registered handler."""


class WrongArgCountError(RedisLiteError):
    """Raised when a command is called with the wrong number of arguments."""


class NotAnIntegerError(RedisLiteError):
    """Raised when a value cannot be parsed as an integer for INCR-style ops."""

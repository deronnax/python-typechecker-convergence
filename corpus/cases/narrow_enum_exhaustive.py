import enum
from typing import assert_never, reveal_type


class Color(enum.Enum):
    RED = 1
    GREEN = 2
    BLUE = 3


def f(c: Color) -> str:
    if c is Color.RED:
        return "r"
    reveal_type(c)
    if c == Color.GREEN:
        return "g"
    reveal_type(c)
    if c is Color.BLUE:
        return "b"
    assert_never(c)

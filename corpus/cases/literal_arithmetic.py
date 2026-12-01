from typing import Literal, reveal_type


def f(a: Literal[1], b: Literal[2], s: Literal["x"]) -> None:
    reveal_type(a + b)
    reveal_type(-a)
    reveal_type(s + "y")
    reveal_type(a < b)

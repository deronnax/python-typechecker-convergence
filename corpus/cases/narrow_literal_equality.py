from typing import Literal, reveal_type


def f(x: Literal["a", "b", "c"], y: str) -> None:
    if x == "a":
        reveal_type(x)
    else:
        reveal_type(x)
    if y == "a":
        reveal_type(y)
    if y in ("a", "b"):
        reveal_type(y)

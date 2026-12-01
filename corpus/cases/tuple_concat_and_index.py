from typing import reveal_type

t = (1, "a") + (2.0,)
reveal_type(t)
reveal_type(t[0])
reveal_type(t[-1])
reveal_type(t[1:])


def g(x: tuple[int, ...], y: tuple[str, str]) -> None:
    reveal_type(x + y)
    reveal_type(x[0])

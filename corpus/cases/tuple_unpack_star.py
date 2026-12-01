from typing import reveal_type

a, *b = (1, "x", 3.0)
reveal_type(a)
reveal_type(b)


def f(t: tuple[int, *tuple[str, ...]]) -> None:
    first, *rest = t
    reveal_type(first)
    reveal_type(rest)

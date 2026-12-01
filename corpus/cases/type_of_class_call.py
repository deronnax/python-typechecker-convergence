from typing import reveal_type


def f(c: type[int], d: type[int | str]) -> None:
    reveal_type(c)
    reveal_type(c())
    reveal_type(d)
    reveal_type(d())

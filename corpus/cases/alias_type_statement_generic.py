from typing import reveal_type

type Pair[T] = tuple[T, T]

a: Pair[int] = (1, 2)
b: Pair[int] = (1, "x")
c: Pair[int, str]


def f(d: Pair) -> None:
    reveal_type(d)

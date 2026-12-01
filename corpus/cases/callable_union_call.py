from collections.abc import Callable
from typing import reveal_type


def f(g: Callable[[int], str] | Callable[[int], int]) -> None:
    reveal_type(g(1))

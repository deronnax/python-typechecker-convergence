from collections.abc import Callable
from typing import reveal_type


def f(x: int | Callable[[], int]) -> None:
    if callable(x):
        reveal_type(x)
    else:
        reveal_type(x)

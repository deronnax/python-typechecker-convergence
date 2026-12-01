from typing import reveal_type


def f() -> None:
    x = []
    y = {}
    reveal_type(x)
    reveal_type(y)

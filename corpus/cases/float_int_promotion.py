from typing import reveal_type


def f(x: float) -> None:
    reveal_type(x)
    if isinstance(x, int):
        reveal_type(x)
    else:
        reveal_type(x)


y: float = 1
reveal_type(y)
z: complex = 1.5
reveal_type(z)

from typing import reveal_type


def f(x: int | str | None, b: bool | str) -> None:
    if isinstance(x, int):
        reveal_type(x)
    elif isinstance(x, str):
        reveal_type(x)
    else:
        reveal_type(x)
    if isinstance(b, int):
        reveal_type(b)
    else:
        reveal_type(b)

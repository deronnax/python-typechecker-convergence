from typing import reveal_type


def f(t: tuple[int] | tuple[int, str] | tuple[int, str, bytes]) -> None:
    if len(t) == 2:
        reveal_type(t)
    else:
        reveal_type(t)

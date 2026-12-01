from typing import reveal_type


def get() -> int | None:
    return None


def f(x: int | None, items: list[int]) -> None:
    if (v := get()) is not None:
        reveal_type(v)
    if x in items:
        reveal_type(x)

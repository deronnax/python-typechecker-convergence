from typing import reveal_type


def f(a: int | None, b: str | None, c: list[int] | None) -> None:
    if a:
        reveal_type(a)
    else:
        reveal_type(a)
    if not b:
        reveal_type(b)
    if c:
        reveal_type(c)

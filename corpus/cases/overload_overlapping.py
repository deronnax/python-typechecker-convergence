from typing import overload


@overload
def f(x: int) -> int: ...
@overload
def f(x: object) -> str: ...
def f(x: object) -> int | str:
    return 0

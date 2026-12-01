from typing import overload, reveal_type


@overload
def conv(x: int) -> str: ...
@overload
def conv(x: str) -> int: ...
def conv(x: int | str) -> int | str:
    return x


def use(v: int | str) -> None:
    reveal_type(conv(v))

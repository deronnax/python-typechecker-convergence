from typing import overload, reveal_type


@overload
def conv(x: int) -> str: ...
@overload
def conv(x: str) -> int: ...
def conv(x: int | str) -> int | str:
    return x


reveal_type(conv(1))
reveal_type(conv("a"))
conv(1.5)

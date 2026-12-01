from typing import overload


@overload
def g(x: int) -> int: ...
@overload
def g(x: str) -> str: ...

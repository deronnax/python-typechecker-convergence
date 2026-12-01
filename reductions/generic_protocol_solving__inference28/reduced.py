from collections.abc import Iterable
from typing import reveal_type

def flat[T](xs: Iterable[Iterable[T]]) -> list[T]:
    return [y for x in xs for y in x]
reveal_type(flat([[1], ['a']]))

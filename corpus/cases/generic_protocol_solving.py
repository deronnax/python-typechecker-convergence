from collections.abc import Iterable
from typing import Protocol, reveal_type


class SupportsGet[T](Protocol):
    def get(self) -> T: ...


class Box:
    def get(self) -> int:
        return 1


class Weird:
    def get(self) -> int:
        return 1


def pull[T](x: SupportsGet[T]) -> T:
    return x.get()


def flat[T](xs: Iterable[Iterable[T]]) -> list[T]:
    return [y for x in xs for y in x]


reveal_type(pull(Box()))
reveal_type(flat([[1], ["a"]]))
reveal_type(flat([(1, 2), [3]]))

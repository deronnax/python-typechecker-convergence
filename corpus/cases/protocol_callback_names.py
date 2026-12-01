from typing import Protocol


class Cb(Protocol):
    def __call__(self, x: int) -> int: ...


def same(x: int) -> int:
    return x


def renamed(y: int) -> int:
    return y


def posonly(x: int, /) -> int:
    return x


a: Cb = same
b: Cb = renamed
c: Cb = posonly

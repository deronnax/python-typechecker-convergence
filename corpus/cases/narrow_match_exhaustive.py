from dataclasses import dataclass
from typing import assert_never


@dataclass
class A:
    x: int


@dataclass
class B:
    y: str


def ok(v: A | B) -> int:
    match v:
        case A(x=n):
            return n
        case B():
            return 0
        case _:
            assert_never(v)


def not_exhaustive(v: A | B) -> int:
    match v:
        case A():
            return 1
        case _:
            assert_never(v)

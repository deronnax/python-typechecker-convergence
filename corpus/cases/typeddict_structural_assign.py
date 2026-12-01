from typing import NotRequired, TypedDict


class Small(TypedDict):
    a: int


class Big(TypedDict):
    a: int
    b: str


class OptA(TypedDict):
    a: NotRequired[int]


def f(big: Big, small: Small, opt: OptA) -> None:
    x: Small = big
    y: Big = small
    z: Small = opt
    w: OptA = small

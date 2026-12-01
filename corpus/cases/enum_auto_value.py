from enum import Enum, IntEnum, auto
from typing import reveal_type


class E(Enum):
    A = auto()
    B = auto()


class N(IntEnum):
    ONE = 1


reveal_type(E.A.value)
reveal_type(N.ONE.value)
reveal_type(N.ONE + 1)

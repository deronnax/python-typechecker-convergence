from typing import Final, Literal, reveal_type

A: Final = 3
B = 3
C: Final[int] = 3
D: Literal[3] = 3

reveal_type(A)
reveal_type(B)
reveal_type(C)
reveal_type(D)


def f() -> None:
    x = 3
    reveal_type(x)

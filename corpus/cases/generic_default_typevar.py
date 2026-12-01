from typing import reveal_type


class Pair[A, B = int]:
    def __init__(self, a: A, b: B | None = None) -> None:
        self.a = a
        self.b = b


def f(x: Pair[str]) -> None:
    reveal_type(x)


reveal_type(Pair("s", 1))
reveal_type(Pair("s"))

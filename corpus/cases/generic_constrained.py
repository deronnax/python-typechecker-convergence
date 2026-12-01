from typing import reveal_type


def first[T: (int, str)](a: T, b: T) -> T:
    return a


reveal_type(first(True, 1))
reveal_type(first("a", "b"))
first(1, "b")
first(1.5, 2.5)

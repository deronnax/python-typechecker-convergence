from typing import reveal_type


def identity[T](value: T) -> T:
    return value


reveal_type(identity(42))
reveal_type(identity("a"))
reveal_type(identity([1, 2]))

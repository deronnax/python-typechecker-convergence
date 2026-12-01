from typing import reveal_type


def untyped(func):
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)

    return wrapper


@untyped
def add(a: int, b: int) -> int:
    return a + b


reveal_type(add)
reveal_type(add(1, 2))
add("x")

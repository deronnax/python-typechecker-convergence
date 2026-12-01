from typing import TypeIs, reveal_type


def is_int(v: int | str) -> TypeIs[int]:
    return isinstance(v, int)


def bad(v: int) -> TypeIs[str]:
    return True


def f(v: int | str) -> None:
    if is_int(v):
        reveal_type(v)
    else:
        reveal_type(v)

from typing import TypeGuard, reveal_type


def is_str_list(v: list[object]) -> TypeGuard[list[str]]:
    return all(isinstance(x, str) for x in v)


def f(v: list[object]) -> None:
    if is_str_list(v):
        reveal_type(v)
    else:
        reveal_type(v)

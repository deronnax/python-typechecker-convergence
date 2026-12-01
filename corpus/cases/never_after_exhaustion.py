from typing import assert_never, reveal_type


def f(x: int | str) -> None:
    if isinstance(x, int):
        reveal_type(x)
    elif isinstance(x, str):
        reveal_type(x)
    else:
        reveal_type(x)
        assert_never(x)

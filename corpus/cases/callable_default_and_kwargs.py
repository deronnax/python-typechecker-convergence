from collections.abc import Callable


def extra_default(x: int, y: int = 0) -> int:
    return 0


def varargs(*args: int) -> int:
    return 0


def kw_only_required(x: int, *, k: str) -> int:
    return 0


def too_few() -> int:
    return 0


a: Callable[[int], int] = extra_default
b: Callable[[int], int] = varargs
c: Callable[[int], int] = kw_only_required
d: Callable[[int], int] = too_few

from collections.abc import Callable


def logged[**P, R](func: Callable[P, R]) -> Callable[P, R]:
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        return func(*args, **kwargs)

    return wrapper


@logged
def add(a: int, b: int = 0) -> int:
    return a + b


add(1, 2)
add("x")  # E
add(1, 2, 3)  # E

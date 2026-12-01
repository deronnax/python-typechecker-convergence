from collections.abc import Callable
from typing import Concatenate, reveal_type


class Request: ...


def with_request[**P, R](f: Callable[Concatenate[Request, P], R]) -> Callable[P, R]:
    def inner(*args: P.args, **kwargs: P.kwargs) -> R:
        return f(Request(), *args, **kwargs)

    return inner


@with_request
def handler(req: Request, name: str, *, count: int = 1) -> str:
    return name * count


reveal_type(handler)
handler("a", count=2)
handler(Request(), "a")

from typing import reveal_type


def args_to_tuple[*Ts](*args: *Ts) -> tuple[*Ts]:
    return args


def head[T, *Ts](t: tuple[T, *Ts]) -> T:
    return t[0]


reveal_type(args_to_tuple(1, "a", 2.0))
reveal_type(args_to_tuple())
reveal_type(head((1, "a", b"")))

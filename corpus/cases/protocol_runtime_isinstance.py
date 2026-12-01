from typing import Protocol, reveal_type, runtime_checkable


class P(Protocol):
    def m(self) -> int: ...


@runtime_checkable
class RP(Protocol):
    def m(self) -> int: ...


def not_runtime_checkable(x: object) -> None:
    if isinstance(x, P):
        reveal_type(x)


def runtime_checkable_ok(x: object) -> None:
    if isinstance(x, RP):
        reveal_type(x)

from dataclasses import dataclass
from typing import Protocol


class HasX(Protocol):
    x: int


class HasROX(Protocol):
    @property
    def x(self) -> int: ...


class WithProperty:
    @property
    def x(self) -> int:
        return 0


@dataclass(frozen=True)
class Frozen:
    x: int


a: HasX = WithProperty()
b: HasROX = WithProperty()
c: HasX = Frozen(1)
d: HasROX = Frozen(1)

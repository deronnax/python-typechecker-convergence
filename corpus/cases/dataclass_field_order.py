from dataclasses import dataclass


@dataclass
class A:
    x: int = 0
    y: str


@dataclass(frozen=True)
class B:
    x: int


B(1).x = 2

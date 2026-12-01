from abc import ABC, abstractmethod
from typing import Protocol


class Shape(ABC):
    @abstractmethod
    def area(self) -> float: ...


class Proto(Protocol):
    def m(self) -> None: ...


Shape()
Proto()

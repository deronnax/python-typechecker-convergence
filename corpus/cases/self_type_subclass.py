from typing import Self


class Base:
    def clone(self) -> Self:
        return self


class Child(Base):
    def only_child(self) -> None: ...


Child().clone().only_child()
Base().clone().only_child()  # E

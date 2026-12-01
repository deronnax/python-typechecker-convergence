from typing import Final, final

LIMIT: Final = 10
LIMIT = 11  # E


class Base:
    @final
    def m(self) -> None: ...


class Child(Base):
    def m(self) -> None: ...  # E

from typing import Protocol


class Closeable(Protocol):
    def close(self) -> None: ...


class Good:
    def close(self) -> None:
        pass


class Bad:
    def open(self) -> None:
        pass


a: Closeable = Good()
b: Closeable = Bad()  # E

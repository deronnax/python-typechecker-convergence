class ReadOnlyBox[T]:
    def __init__(self, item: T) -> None:
        self._item = item

    def get(self) -> T:
        return self._item


class MutableBox[T]:
    def __init__(self, item: T) -> None:
        self.item = item


a: ReadOnlyBox[float] = ReadOnlyBox[int](1)
b: MutableBox[float] = MutableBox[int](1)  # E

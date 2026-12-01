class Base:
    def f(self, x: int) -> int:
        return x

    def g(self, x: int) -> object:
        return x


class Child(Base):
    def f(self, x: bool) -> int:
        return 0

    def g(self, x: int) -> int:
        return 0

from typing import NewType

UserId = NewType("UserId", int)
Bad = NewType("Bad", int | str)

a: UserId = UserId(1)
b: UserId = 1
c: int = UserId(1)


class Sub(UserId): ...

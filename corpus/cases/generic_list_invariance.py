from collections.abc import Sequence

ints: list[int] = [1]
bad: list[float] = ints  # E
ok: Sequence[float] = ints

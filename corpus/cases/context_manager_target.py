from contextlib import contextmanager
from collections.abc import Iterator
from typing import reveal_type


@contextmanager
def cm() -> Iterator[int]:
    yield 1


with cm() as v:
    reveal_type(v)
with open("x") as fh:
    reveal_type(fh)
with open("x", "rb") as fb:
    reveal_type(fb)

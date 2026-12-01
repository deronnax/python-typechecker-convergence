from collections.abc import Callable
from typing import reveal_type

f: Callable[[int], int] = lambda x: reveal_type(x)
g = lambda a, b=1: a
reveal_type(g)

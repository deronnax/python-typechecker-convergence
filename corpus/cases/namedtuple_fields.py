from typing import NamedTuple, reveal_type


class Point(NamedTuple):
    x: int
    y: str = "a"


p = Point(1)
reveal_type(p.x)
reveal_type(p[1])
a, b = p
reveal_type(a)
reveal_type(b)
reveal_type(p._replace(x=2))
reveal_type(p._fields)

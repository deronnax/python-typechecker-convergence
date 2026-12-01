from enum import Enum
from typing import reveal_type


class Color(Enum):
    RED = 1
    GREEN = "g"


reveal_type(Color.RED)
reveal_type(Color.RED.value)
reveal_type(Color.RED.name)
reveal_type(Color("g"))


def f(c: Color) -> None:
    reveal_type(c.value)
    reveal_type(c.name)

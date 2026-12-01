from typing import reveal_type


def f(d: dict[str, int]) -> None:
    reveal_type(d.get("a"))
    reveal_type(d.get("a", None))
    reveal_type(d.get("a", "x"))
    reveal_type(d.get("a", 0))

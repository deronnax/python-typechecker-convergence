from typing import reveal_type

reveal_type([1, 2, 3])
reveal_type([1, "a"])
reveal_type({"a": 1, "b": "x"})
reveal_type({1, 2})
reveal_type((1, "a"))
reveal_type([])
reveal_type(1 if input() else "a")

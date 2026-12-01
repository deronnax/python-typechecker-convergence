def typed(x: str | None) -> int:
    return x.count("a")


def untyped(x):
    y: int = "s"
    return y

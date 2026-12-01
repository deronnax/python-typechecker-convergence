from typing import ReadOnly, TypedDict


class Config(TypedDict):
    name: ReadOnly[str]
    retries: int


def f(c: Config) -> None:
    c["retries"] = 3
    c["name"] = "x"  # E

from typing import NotRequired, TypedDict


class Movie(TypedDict):
    name: str
    year: NotRequired[int]


def f(m: Movie) -> None:
    m["year"]
    if "year" in m:
        m["year"]
    m.get("year")

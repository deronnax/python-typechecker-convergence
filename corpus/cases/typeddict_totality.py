from typing import NotRequired, TypedDict


class Movie(TypedDict):
    name: str
    year: NotRequired[int]


a: Movie = {"name": "x"}
b: Movie = {"year": 1}  # E
c: Movie = {"name": "x", "rating": 5}  # E

from typing import TypedDict, Unpack


class Opts(TypedDict):
    verbose: bool
    level: int


def run(**kwargs: Unpack[Opts]) -> None: ...


run(verbose=True, level=1)
run(verbose=True)
run(verbose=True, level="x")
run(verbose=True, level=1, extra=0)

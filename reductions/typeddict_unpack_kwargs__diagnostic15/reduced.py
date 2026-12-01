from typing import TypedDict, Unpack

class Opts(TypedDict):
    ...

def run(**kwargs: Unpack[Opts]) -> None:
    ...
run(verbose=True, level=1, extra=0)

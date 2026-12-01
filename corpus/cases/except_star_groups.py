from typing import reveal_type


def risky() -> None:
    raise ValueError


try:
    risky()
except* ValueError as eg:
    reveal_type(eg)
except* (TypeError, KeyError) as eg2:
    reveal_type(eg2)
    reveal_type(eg2.exceptions)

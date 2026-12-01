import asyncio
from typing import reveal_type


async def fetch() -> int:
    return 1


async def main() -> None:
    coro = fetch()
    _ = reveal_type(coro)
    reveal_type(await coro)
    reveal_type(await asyncio.gather(fetch(), fetch()))

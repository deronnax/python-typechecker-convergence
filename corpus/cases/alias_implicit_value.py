from typing import TypeAlias, reveal_type

A = int | str
B: TypeAlias = int | str
type C = int | str

reveal_type(A)
reveal_type(B)
reveal_type(C)
reveal_type(C.__value__)

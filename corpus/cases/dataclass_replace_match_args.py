from dataclasses import dataclass, replace
from typing import reveal_type


@dataclass
class C:
    a: int
    b: str = ""


c = C(1)
reveal_type(replace(c, a=2))
reveal_type(C.__match_args__)
reveal_type(c.__dataclass_fields__)

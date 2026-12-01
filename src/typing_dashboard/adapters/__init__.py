from __future__ import annotations

from typing_dashboard.adapters.base import Adapter
from typing_dashboard.adapters.mypy_family import Mypy, Zuban
from typing_dashboard.adapters.pycroscope import Pycroscope
from typing_dashboard.adapters.pyrefly import Pyrefly
from typing_dashboard.adapters.pyright import Pyright
from typing_dashboard.adapters.ty import Ty

ALL_ADAPTERS: dict[str, Adapter] = {
    a.name: a for a in (Mypy(), Pyright(), Pyrefly(), Ty(), Zuban(), Pycroscope())
}

__all__ = ["ALL_ADAPTERS", "Adapter"]

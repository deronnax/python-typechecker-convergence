from __future__ import annotations

from typing_dashboard.adapters.base import Adapter
from typing_dashboard.adapters.mypy_family import Mypy, Zuban
from typing_dashboard.adapters.pyrefly import Pyrefly
from typing_dashboard.adapters.pyright import Basedpyright, Pyright
from typing_dashboard.adapters.ty import Ty

ALL_ADAPTERS: dict[str, Adapter] = {
    a.name: a for a in (Mypy(), Pyright(), Basedpyright(), Pyrefly(), Ty(), Zuban())
}

__all__ = ["ALL_ADAPTERS", "Adapter"]

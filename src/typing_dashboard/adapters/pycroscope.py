from __future__ import annotations

from typing_dashboard.adapters.base import Adapter, Invocation


class Pycroscope(Adapter):
    """Declared but unsupported: Pycroscope imports (hence executes) the analyzed module.

    The harness treats corpus programs as untrusted and never executes them, so this
    adapter reports UNSUPPORTED instead of running it. See docs/methodology.md.
    """

    name = "pycroscope"
    display_name = "Pycroscope"
    homepage = "https://github.com/JelleZijlstra/pycroscope"
    executable = "pycroscope"
    profile = "not run: imports the analyzed code, which violates the no-execution rule"

    def invocation(self, exe: str, python_version: str, filename: str, profile: str) -> Invocation:
        raise NotImplementedError

    def parse(self, stdout: str, stderr: str, exit_code: int):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def supports_python(self, python_version: str) -> bool:
        return False

"""Conservative normalization of revealed types (rules versioned by NORMALIZATION_VERSION).

Only purely cosmetic differences are removed:

1. Module qualification of ``builtins``/``typing``/``typing_extensions`` names and of the
   module under test (``case.``), e.g. ``builtins.int`` -> ``int``.
2. String-literal quote style inside ``Literal[...]`` (``'a'`` vs ``"a"``).
3. Order of members of a top-level union (``int | str`` == ``str | int``) and of the
   members inside ``Literal[...]`` (``Literal[1, 2]`` == ``Literal[2, 1]``).

Nothing else is rewritten. In particular ``Any``/``Unknown``/``object``/``Never``, literal
vs widened types, and callable rendering are left untouched: a textual difference there is
surfaced as a divergence candidate, never silently merged.
"""

from __future__ import annotations

import re

_QUAL = re.compile(r"\b(?:builtins|typing|typing_extensions|case|__main__)\.(?=[A-Za-z_])")


def _swap_quotes(text: str) -> str:
    """Rewrite single-quoted string tokens to double quotes when that is lossless."""

    def repl(m: re.Match[str]) -> str:
        inner = m.group(1)
        if '"' in inner or "\\" in inner:
            return m.group(0)
        return f'"{inner}"'

    return re.sub(r"'((?:[^'\\]|\\.)*)'", repl, text)


def _split_top_level(text: str, sep: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    quote = ""
    cur: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(text):
                cur.append(text[i + 1])
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
            cur.append(ch)
        elif ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth -= 1
            cur.append(ch)
        elif depth == 0 and text.startswith(sep, i):
            parts.append("".join(cur).strip())
            cur = []
            i += len(sep) - 1
        else:
            cur.append(ch)
        i += 1
    parts.append("".join(cur).strip())
    return parts


def _sort_literal(member: str) -> str:
    if member.startswith("Literal[") and member.endswith("]"):
        inner = member[len("Literal["):-1]
        items = _split_top_level(inner, ", ")
        if len(items) > 1:
            return "Literal[" + ", ".join(sorted(items)) + "]"
    return member


def normalize_revealed(raw: str) -> str:
    text = _QUAL.sub("", raw.strip())
    text = _swap_quotes(text)
    members = [_sort_literal(m) for m in _split_top_level(text, " | ")]
    if len(members) > 1:
        return " | ".join(sorted(members))
    return members[0]


_GRADUAL = re.compile(r"\b(?:Any|Unknown)\b")


def involves_gradual_type(text: str) -> bool:
    """Whether a type mentions Any/Unknown, where equivalence is least trustworthy."""
    return bool(_GRADUAL.search(text))

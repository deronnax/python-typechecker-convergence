from __future__ import annotations

import pytest

from typing_dashboard.normalize import involves_gradual_type, normalize_revealed


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("builtins.int", "int"),
        ("builtins.list[builtins.str]", "list[str]"),
        ("case.Pair[str, int]", "Pair[str, int]"),
        ("Literal['a']", 'Literal["a"]'),
        ("int | str", "str | int"),
        ("Literal[1, 'a']", "Literal['a', 1]"),
        ("list[int | str] | None", "None | list[int | str]"),
    ],
)
def test_cosmetic_differences_are_removed(a: str, b: str) -> None:
    assert normalize_revealed(a) == normalize_revealed(b)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Any", "Unknown"),
        ("Any", "object"),
        ("Never", "NoReturn"),
        ("int", "Literal[1]"),
        ("Literal[1]?", "Literal[1]"),
        ("list[Any]", "list[object]"),
        ("Literal['a|b']", "Literal['a']"),
    ],
)
def test_semantic_differences_are_kept(a: str, b: str) -> None:
    assert normalize_revealed(a) != normalize_revealed(b)


def test_union_inside_brackets_is_not_reordered_at_top_level_only() -> None:
    assert normalize_revealed("list[str | int]") == "list[str | int]"


def test_quote_with_pipe_is_not_split() -> None:
    assert normalize_revealed("Literal['a | b']") == 'Literal["a | b"]'


def test_gradual_detection() -> None:
    assert involves_gradual_type("list[Unknown]") and involves_gradual_type("Any")
    assert not involves_gradual_type("Anything")

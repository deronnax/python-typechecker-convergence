from __future__ import annotations

import tomllib
from pathlib import Path

from typing_dashboard.concepts import AREA_TERMS, GLOSSARY, key_for_tag
from typing_dashboard.render import term

ROOT = Path(__file__).parent.parent


def test_every_exploratory_tag_has_a_concept() -> None:
    data = tomllib.loads((ROOT / "corpus/manifest.toml").read_text())
    tags = {t for c in data["case"] for t in c["tags"]}
    assert [t for t in tags if key_for_tag(t) is None] == []


def test_area_terms_point_to_existing_concepts() -> None:
    assert set(AREA_TERMS.values()) <= set(GLOSSARY)


def test_concepts_are_well_formed() -> None:
    for key, c in GLOSSARY.items():
        assert key == key.lower() and " " not in key
        assert c.title and len(c.summary) > 30
        assert c.url is None or c.url.startswith("https://")


def test_term_is_a_real_link_with_tooltip_and_escapes() -> None:
    html = term("variance", "variance", 1)
    assert 'href="../concepts.html#variance"' in html and 'data-term="variance"' in html and "title=" in html
    assert term("nope", "<b>x</b>") == "&lt;b&gt;x&lt;/b&gt;"
    assert term(None, "plain") == "plain"

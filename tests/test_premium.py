"""Tests for tools/premium.py, the banner SVG generator."""
import base64
import io
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable

import pytest
from fontTools.ttLib import TTFont

import premium

ROOT = Path(__file__).resolve().parent.parent
SVG = "{http://www.w3.org/2000/svg}"
FONT_RE = re.compile(r"font-family:(\w+);font-weight:(\d+);src:url\(data:font/woff;base64,([^)]*)\)")


def strip_fonts(svg: str) -> str:
    """The SVG markup without the embedded font bytes. Font bytes depend on the
    fontTools/zlib version, so they are checked by coverage, not by equality."""
    return FONT_RE.sub(r"font-family:\1;font-weight:\2;src:url(FONT)", svg)


@pytest.fixture
def out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(premium, "OUT", str(tmp_path))
    return tmp_path


@pytest.fixture(scope="module")
def heroes(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    d = tmp_path_factory.mktemp("hero")
    old = premium.OUT
    premium.OUT = str(d)
    try:
        return {th: Path(premium.hero(th)).read_text() for th in premium.THEMES}
    finally:
        premium.OUT = old


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_hero_matches_committed_asset(heroes: dict[str, str], theme: str) -> None:
    committed = (ROOT / "assets" / f"hero-{theme}.svg").read_text()
    assert strip_fonts(heroes[theme]) == strip_fonts(committed)


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_hero_is_valid_svg(heroes: dict[str, str], theme: str) -> None:
    root = ET.fromstring(heroes[theme])
    assert root.tag == SVG + "svg"
    assert root.get("viewBox") == "0 0 1200 520"
    assert root.findtext(SVG + "title") == "hey, i'm arjan."


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_hero_references_resolve(heroes: dict[str, str], theme: str) -> None:
    svg = heroes[theme]
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    refs = set(re.findall(r"url\(#([^)]+)\)", svg))
    assert refs and refs <= ids


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_hero_animation_timelines_are_well_formed(heroes: dict[str, str], theme: str) -> None:
    root = ET.fromstring(heroes[theme])
    checked = 0
    for el in root.iter():
        kt = el.get("keyTimes")
        if kt is None:
            continue
        times = [float(x) for x in kt.split(";")]
        assert times[0] == 0 and times[-1] == 1, kt
        assert times == sorted(times), kt
        values, points, splines = el.get("values"), el.get("keyPoints"), el.get("keySplines")
        if values is not None:
            assert len(values.split(";")) == len(times)
        if points is not None:
            assert len(points.split(";")) == len(times)
        if splines is not None and el.get("calcMode") == "spline":
            assert len(splines.split(";")) == len(times) - 1
        checked += 1
    assert checked > 50


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_embedded_fonts_cover_every_character_drawn(heroes: dict[str, str], theme: str) -> None:
    svg = heroes[theme]
    fonts: dict[str, set[int]] = {}
    for fam, _wt, b64 in FONT_RE.findall(svg):
        f = TTFont(io.BytesIO(base64.b64decode(b64)))
        fonts.setdefault(fam, set()).update(f.getBestCmap())
    assert set(fonts) == {"mono", "geist", "deva"}
    root = ET.fromstring(svg)
    for el in root.iter(SVG + "text"):
        fam = el.get("font-family", "")
        text = "".join(el.itertext())
        missing = {c for c in text if c.strip() and ord(c) not in fonts[fam]}
        assert not missing, (fam, missing)


def test_hero_render_is_byte_deterministic(out: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    a = Path(premium.hero("dark")).read_bytes()
    premium.OUT = str(tmp_path_factory.mktemp("again"))
    b = Path(premium.hero("dark")).read_bytes()
    assert a == b


@pytest.mark.parametrize("card", premium.CARDS, ids=[c[0] for c in premium.CARDS])
def test_cards_render_valid_svg(out: Path, card: tuple[str, str, str, str, str, Callable[[premium.Art], None]]) -> None:
    path = premium.card("dark", *card)
    assert os.path.dirname(path) == str(out)
    root = ET.fromstring(Path(path).read_text())
    assert root.get("viewBox") == "0 0 600 340"
    texts = ["".join(t.itertext()) for t in root.iter(SVG + "text")]
    name, fig, title, sub, meta, _ = card
    for s in (fig, title, sub, meta):
        assert s in texts


def test_width_uses_font_metrics() -> None:
    assert premium.width("", "geist", 70) == 0
    w1 = premium.width("i", "geist", 70)
    w2 = premium.width("m", "geist", 70)
    assert 0 < w1 < w2
    # advance width scales linearly with size
    assert premium.width("arjan", "geist", 140) == pytest.approx(2 * premium.width("arjan", "geist", 70))
    # mono: every glyph has the same advance
    assert premium.width("iiii", "mono", 12) == pytest.approx(premium.width("mmmm", "mono", 12))
    # tracking adds track*size between each pair of letters
    assert premium.width("abc", "geist", 10, .1) == pytest.approx(premium.width("abc", "geist", 10) + 2 * 1.0)


def test_text_escapes_markup() -> None:
    a = premium.Art("dark", 10, 10, "t")
    el = a.text(0, 0, "<a & 'b'>", "mono")
    assert "&lt;a &amp; &#x27;b&#x27;&gt;" in el
    assert ET.fromstring(el.replace("<text", '<text xmlns="http://www.w3.org/2000/svg"', 1)).text == "<a & 'b'>"
    assert a.used["mono"] == set("<a & 'b'>")


def test_ascii_field_is_seeded() -> None:
    a1, a2 = premium.Art("dark", 100, 100, "t"), premium.Art("dark", 100, 100, "t")
    assert premium.ascii_field(a1, 0, 0, 200, 100, 7) == premium.ascii_field(a2, 0, 0, 200, 100, 7)
    assert premium.ascii_field(a1, 0, 0, 200, 100, 7) != premium.ascii_field(a1, 0, 0, 200, 100, 8)

"""Tests for tools/readme.py and tools/preview.py."""
from pathlib import Path

import preview
import readme

ROOT = Path(__file__).resolve().parent.parent


def test_committed_readme_matches_generator() -> None:
    assert (ROOT / "README.md").read_text() == readme.README


def test_write_creates_readme(tmp_path: Path) -> None:
    path = readme.write(str(tmp_path))
    assert Path(path) == tmp_path / "README.md"
    assert Path(path).read_text() == readme.README


def test_readme_banner_uses_both_theme_assets() -> None:
    first = readme.README.splitlines()[0]
    assert '<source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">' in first
    assert 'src="assets/hero-light.svg"' in first
    for theme in ("dark", "light"):
        assert (ROOT / "assets" / f"hero-{theme}.svg").is_file()


def test_force_pins_picture_to_one_theme() -> None:
    body = ('<picture><source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">'
            '<img src="assets/hero-light.svg"></picture>')
    assert preview.force(body, "dark") == '<picture><img src="assets/hero-dark.svg"></picture>'
    assert preview.force(body, "light") == '<picture><img src="assets/hero-light.svg"></picture>'


def test_page_shows_both_panels() -> None:
    html = preview.page('<img src="a-light.svg">')
    assert html.count("<article class=markdown-body>") == 2
    assert 'src="a-light.svg"' in html and 'src="a-dark.svg"' in html

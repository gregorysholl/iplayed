"""Top-level pages omit the page heading; detail pages and 404 retain it."""

import json
import shutil
import subprocess
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import pytest

import completions_to_markdown as ctm
import public_completions as pc
from data_schema import BaseIGDBGame, BaseIGDBNamedEntity, BaseIGDBReference, DataEntry, PersonalCompletion

REPO_ROOT = Path(__file__).resolve().parent.parent
SSG_DIR = REPO_ROOT / "iplayed_ssg"
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


class HeadingCollector(HTMLParser):
    """Collect every heading element as ``(level, text, class_attr)`` in
    document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings: list[tuple[int, str, str]] = []
        self._current: list | None = None

    def handle_starttag(self, tag, attrs):
        if tag in HEADING_TAGS:
            self._current = [int(tag[1]), "", dict(attrs).get("class", "")]

    def handle_data(self, data):
        if self._current is not None:
            self._current[1] += data

    def handle_endtag(self, tag):
        if self._current is not None and tag == f"h{self._current[0]}":
            self.headings.append((self._current[0], self._current[1].strip(), self._current[2]))
            self._current = None


def headings_of(html_path: Path) -> list[tuple[int, str, str]]:
    collector = HeadingCollector()
    collector.feed(html_path.read_text(encoding="utf-8"))
    collector.close()
    return collector.headings


def _zola_build(site_dir: Path) -> None:
    """Run ``zola build`` in ``site_dir`` using the project's toolchain.

    Prefers a ``zola`` on PATH (as in CI); otherwise falls back to the repo's
    nix shell (``nix-shell --run 'cd <site_dir> && zola build'``).
    """
    zola = shutil.which("zola")
    if zola:
        cmd, cwd = [zola, "build"], site_dir
    elif shutil.which("nix-shell"):
        cmd, cwd = ["nix-shell", "--run", f"cd {site_dir} && zola build"], REPO_ROOT
    else:
        pytest.skip("neither zola nor nix-shell is available to build the site")
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=900)
    assert result.returncode == 0, (
        f"zola build failed (cmd={cmd}, cwd={cwd}):\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def _game_entry(game_id: int, slug: str, name: str, platform: str, rating: int | None) -> DataEntry:
    game = BaseIGDBGame(
        _id=game_id,
        slug=slug,
        name=name,
        game_type=0,
        url=f"https://www.igdb.com/games/{slug}",
        genres=[
            BaseIGDBNamedEntity(
                _id=game_id,
                name="Platformer",
                slug="platformer",
                url="https://www.igdb.com/genres/platformer",
                updated_at=1,
                created_at=1,
            )
        ],
    )
    completion = PersonalCompletion(
        last_played_at=date(2024, 1, game_id),
        hours_played=float(game_id),
        played_platforms=[BaseIGDBReference(_id=1, name=platform)],
        rating=rating,
    )
    return DataEntry(game=game, completion=completion)


@pytest.fixture(scope="module")
def built_site(tmp_path_factory) -> Path:
    """A throwaway copy of ``iplayed_ssg`` with two games generated through the
    project's own ``completions_to_markdown`` pipeline, built with ``zola build``.
    Returns the site directory; the output is at ``<site>/public``."""
    site_dir = tmp_path_factory.mktemp("headings_site") / "iplayed_ssg"
    shutil.copytree(SSG_DIR, site_dir)

    # Hermetic content: only the checked-in section file plus the games
    # generated below (generated game markdown is gitignored in the real site).
    games_dir = site_dir / "content" / "games"
    for stale in games_dir.glob("*.md"):
        if stale.name != "_index.md":
            stale.unlink()
    shutil.rmtree(site_dir / "public", ignore_errors=True)

    entries = [
        _game_entry(1, "alpha-game", "Alpha Game", "PC (Microsoft Windows)", 9),
        _game_entry(2, "beta-game", "Beta Game", "PlayStation 5", None),
    ]
    completions_path = site_dir.parent / "completions.json"
    completions_path.write_text(
        json.dumps([e.model_dump(mode="json") for e in entries], indent=4, ensure_ascii=True),
        encoding="utf-8",
    )
    ctm.generate_markdown_files(str(completions_path), str(games_dir))
    assert len(list(games_dir.glob("*.md"))) == 3, "expected _index.md plus the two generated games"

    # The documented build step also writes the trimmed completions.json into
    # static/, which templates/index.html loads via get_url(path="completions.json").
    pc.write_public_completions(str(completions_path), str(site_dir / "static" / "completions.json"))

    _zola_build(site_dir)
    return site_dir


@pytest.mark.parametrize("template", ["index.html", "games.html", "taxonomy_list.html"])
def test_top_level_templates_omit_h1(template):
    assert not any(level == 1 for level, _, _ in headings_of(SSG_DIR / "templates" / template))


def test_rendered_page_headings(built_site):
    public = built_site / "public"
    pages = {path.relative_to(public) for path in public.rglob("*.html")}
    assert {
        Path("index.html"), Path("games/index.html"), Path("404.html"),
        Path("games/alpha-game/index.html"), Path("genres/index.html"),
    } <= pages
    for path in pages:
        headings = headings_of(public / path)
        h1s = [h for h in headings if h[0] == 1]
        if path == Path("404.html"):
            assert len(h1s) == 1 and h1s[0][1] == "System"
        elif len(path.parts) <= 2:
            assert not h1s, path
        else:
            assert len(h1s) == 1 and h1s[0] == headings[0], path
            assert "mako-breadcrumb-page" in h1s[0][2], path
        assert all(level <= 3 for level, _, _ in headings), path


def test_top_level_content_headings_remain(built_site):
    public = built_site / "public"
    home = headings_of(public / "index.html")
    assert home and home[0][0] == 2
    assert all(level == 2 for level, _, css in home if "mako-chart-title" in css)
    for path in ("games/index.html", "genres/platformer/index.html"):
        cards = [title for level, title, css in headings_of(public / path) if level == 2 and "mako-card-title" in css]
        assert sorted(cards) == ["Alpha Game", "Beta Game"]

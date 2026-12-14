"""Contract tests for the vendored materia-ui CSS reskin.

The site keeps Zola/Tera/vanilla JS and ships the framework-free
``@bruceblay/materia-ui-css`` package as a self-hosted stylesheet (default FF7
blue window theme). The contract locked here:

- ``static/css/mako/`` contains the minified stylesheet, its fonts, sprites,
  upstream license and the pinned version/provenance note,
- the vendored stylesheet references only self-hosted relative files (no
  ``data:`` images, no absolute http(s) URLs) so the CSP can stay at
  ``'self'``,
- ``templates/base.html`` loads the stylesheet before the site stylesheet via
  ``assets::asset_url()``, preloads the Reactor7 font and puts ``mako-root``
  on ``<body>``,
- no site template or static script opts into another materia theme at
  runtime (the site is dark-only with the default blue window palette),
- ``iplayed_ssg/package.json`` pins the package and exposes the vendoring
  script, so the committed output can be regenerated.

Pure stdlib. Run from the repo root::

    uv run pytest tests/test_materia_ui.py
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SSG_DIR = REPO_ROOT / "iplayed_ssg"
MAKO_DIR = SSG_DIR / "static" / "css" / "mako"
MAKO_CSS = MAKO_DIR / "mako.min.css"
VERSION_FILE = MAKO_DIR / "VERSION"
BASE_HTML = SSG_DIR / "templates" / "base.html"
TEMPLATES_DIR = SSG_DIR / "templates"
STATIC_JS_DIR = SSG_DIR / "static" / "js"
PACKAGE_JSON = SSG_DIR / "package.json"

PINNED_VERSION = "0.1.3"

REQUIRED_ASSETS = [
    "mako.min.css",
    "LICENSE",
    "VERSION",
    "fonts/Reactor7.woff",
    "fonts/silkscreen-700.woff2",
    "fonts/press-start-2p-400.woff2",
    "fonts/OFL.txt",
    "fonts/Reactor7-LICENSE.txt",
    "sprites/cursor.png",
    "sprites/orb-magic.png",
    "sprites/orb-support.png",
    "sprites/orb-command.png",
    "sprites/orb-independent.png",
    "sprites/orb-summon.png",
    "sprites/slot-single.png",
    "sprites/slot-linked.png",
    "sprites/slider-thumb.png",
]


def test_vendored_assets_exist():
    for relative in REQUIRED_ASSETS:
        path = MAKO_DIR / relative
        assert path.is_file(), f"missing vendored materia-ui asset: {path}"
        assert path.stat().st_size > 0, f"{path} must not be empty"


def test_version_file_pins_the_upstream_package():
    text = VERSION_FILE.read_text(encoding="utf-8")
    assert f"@bruceblay/materia-ui-css {PINNED_VERSION}" in text, (
        f"VERSION must pin @bruceblay/materia-ui-css {PINNED_VERSION}, got {text!r}"
    )
    assert "github.com/bruceblay/materia-ui" in text, "VERSION must record the upstream source"


def test_stylesheet_has_no_data_uris_or_remote_assets():
    css = MAKO_CSS.read_text(encoding="utf-8")
    assert "data:image" not in css, (
        "sprites must be extracted to static/css/mako/sprites/ so the CSP does not need data:"
    )
    assert not re.search(r"url\(\s*['\"]?https?://", css), (
        "the vendored stylesheet must not fetch remote fonts/sprites"
    )


def test_every_stylesheet_url_resolves_to_a_vendored_file():
    css = MAKO_CSS.read_text(encoding="utf-8")
    urls = re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", css)
    assert urls, "mako.min.css must reference its fonts and sprites"
    for url in urls:
        if url.startswith(("data:", "http://", "https://")):
            continue
        target = (MAKO_DIR / url).resolve()
        assert target.is_file(), f"stylesheet url({url}) does not resolve to {target}"


def test_package_json_pins_and_vendors_the_css_package():
    import json

    package = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))
    dev = package.get("devDependencies", {})
    assert dev.get("@bruceblay/materia-ui-css") == PINNED_VERSION, (
        f"package.json must pin @bruceblay/materia-ui-css {PINNED_VERSION}, got {dev!r}"
    )
    scripts = package.get("scripts", {})
    assert "vendor:materia" in scripts, "package.json must expose the vendor:materia script"


def test_base_html_loads_mako_before_site_styles():
    text = BASE_HTML.read_text(encoding="utf-8")
    mako = text.find('assets::asset_url(path="css/mako/mako.min.css"')
    site = text.find('assets::asset_url(path="css/style.css"')
    assert mako != -1, "base.html must load css/mako/mako.min.css through the asset macro"
    assert site != -1 and mako < site, "the materia stylesheet must load before css/style.css"
    assert 'css/mako/fonts/Reactor7.woff' in text, "base.html must preload the Reactor7 UI font"
    assert 'class="mako-root' in text, "base.html must put mako-root on <body>"


def test_no_runtime_materia_theme_switching():
    offenders = []
    paths = list(TEMPLATES_DIR.rglob("*.html")) + sorted(STATIC_JS_DIR.glob("*.js"))
    for path in paths:
        if "data-mako-theme" in path.read_text(encoding="utf-8"):
            offenders.append(str(path.relative_to(SSG_DIR)))
    assert not offenders, (
        "the site ships the default blue window theme only; no template/script may set "
        f"data-mako-theme at runtime: {offenders}"
    )

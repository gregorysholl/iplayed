# iplayed

Terminal UI for recording game completions, fetching game data from IGDB, and publishing the data through the Zola static site in `iplayed_ssg`.

## Windows executable

In GitHub **Actions → Build Windows CLI**, open a successful run (or select **Run workflow**) and download the `iplayed-cli-windows-x64` artifact. Extract `iplayed_cli.exe` into a writable folder. You don't need to install Python or uv to run it.

Create a file named `.env` beside the executable with your Twitch Developer Console credentials:

```dotenv
IGDB_CLIENT_ID=your_client_id
IGDB_CLIENT_SECRET=your_client_secret
```

In Windows Terminal, open PowerShell in that folder and run `.\iplayed_cli.exe`. The first run creates an empty `iplayed_cli\data\completions.json` if needed. Keep this folder when updating the executable. Site output defaults to `iplayed_ssg` beside the executable; you can override the paths as shown below.

To use an existing checkout, put the executable in the repository root beside `.env`. Deploying requires Git for Windows and a configured `origin` remote. For local-only use, choose **Delete marker** at the deploy prompt to keep your saved games and dismiss the reminder.

To build `dist\iplayed_cli.exe` yourself, install [uv](https://docs.astral.sh/uv/) and run this from the repository root on Windows:

```powershell
uv run --locked --with pyinstaller==6.22.3 python build_cli.py
```

## Requirements for running from source

- Nix with `nix-shell`, or Python 3.14, [uv](https://docs.astral.sh/uv/), Zola 0.20.0, and Git installed manually
- IGDB API credentials from the Twitch Developer Console to use the CLI
- A modern terminal that supports [Textual](https://textual.textualize.io/)

The repository includes `shell.nix` for the required system tools: Python, uv, Zola 0.20.0, and Git. Python dependencies are installed from the committed `uv.lock` file.

## First-time setup

```sh
git clone --recurse-submodules https://github.com/<your-username>/iplayed.git
cd iplayed
```

If you cloned without `--recurse-submodules`, initialize the Zola theme and the other tracked submodules:

```sh
git submodule update --init --recursive
```

Enter the Nix development shell, if using Nix:

```sh
nix-shell
```

Install the locked Python dependencies:

```sh
uv sync
```

Create `.env` in the repository root. It is loaded automatically by `python-dotenv` and must not be committed:

```dotenv
IGDB_CLIENT_ID=
IGDB_CLIENT_SECRET=
SSG_DIRECTORY=./iplayed_ssg
SSG_CONTENT_DIRECTORY=./iplayed_ssg/content/games
```

`SSG_CONTENT_DIRECTORY` already exists in this checkout. Set the variables to absolute paths instead if the site is stored elsewhere.

## Run the CLI

From the repository root:

```sh
uv run python iplayed_cli/app.py
```

The CLI requires all four `.env` variables, even for screens that do not make an IGDB request. IGDB operations require network access and are subject to API rate limits. Its deploy action also requires Git authentication for the `origin` remote and pushes to `main`.

Use **Tab** / **Shift+Tab** to move between controls and **Esc** to go back.

- **Completions:** **F** opens the filter. Enter a name and press **Enter** to search locally, falling back to IGDB if there are no matches. **G** searches IGDB for the submitted name even when local matches exist. **Esc** clears the search.
- **Tables:** **Enter** or **E** opens the selected game. **X** prompts before deleting a completion. Sort local games by name (**N**), hours (**W**), release date (**Y**), completion date (**Q**) or rating (**R**). Repeat to reverse the order.
- **Editor:** Outside input fields, jump to hours (**H**), rating (**R**), DLC (**L**), details (**D**), platforms (**P**), completion date (**C**), release date (**Y**) or review (**V**). Use **Space** to toggle list items and **←** / **→** to adjust the rating. **Ctrl+S** saves; **Esc** cancels.
- **Last played:** Leave the day or both day and month blank if unknown. `completion.last_played_at` stores `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. Newest-first sorting puts `2024-06-01` before `2024-06`, and `2024` after all known months in 2024. Year-only entries count toward totals but not monthly statistics.
- **Release date:** `game.released_at` defaults to the UTC date of IGDB's `game.first_release_date` timestamp when available. Edit it or clear all three fields to leave it unknown. Refreshing IGDB metadata preserves the saved date.
- **Company credits:** IGDB searches and refreshes populate `game.developers` and `game.publishers` with company IDs and names. Each list contains one entry per company and defaults to `[]` when IGDB has no credits for that role.

## Build the site

Generate Markdown from the completion data and write the trimmed data the site's dashboard fetches:

```sh
uv run python iplayed_cli/completions_to_markdown.py \
  --completions ./iplayed_cli/data/completions.json \
  --target-dir ./iplayed_ssg/content/games
uv run python iplayed_cli/public_completions.py \
  --completions ./iplayed_cli/data/completions.json \
  --output ./iplayed_ssg/static/completions.json
```

`iplayed_cli/data/completions.json` is the full-fidelity store (complete IGDB records) and stays private to the CLI. `public_completions.py` exports only the public fields for each game (slug, name, cover, release and completion dates, hours, rating, played platforms, genres, flags, review) to `iplayed_ssg/static/`.

Serve the site locally:

```sh
zola --root iplayed_ssg serve
```

Create a production build in `iplayed_ssg/public`:

```sh
zola --root iplayed_ssg build
```

The generated game Markdown, the published completion data, and Zola output are ignored by Git. The GitHub Actions workflow runs the same generation and build steps on pushes to `main`.

## UI theme (materia-ui)

The site is skinned with the framework-free [`@bruceblay/materia-ui-css`](https://github.com/bruceblay/materia-ui) package (default blue FF7 window theme, no runtime theme switcher and no sound effects). Zola still builds the HTML from the Tera templates; the package only supplies CSS tokens/components.

The built stylesheet, fonts and sprites are vendored into `iplayed_ssg/static/css/mako/` and committed, so the Zola build does not need Node. To update the upstream package:

```sh
cd iplayed_ssg
nix-shell -p nodejs_22 --run 'npm install && npm run vendor:materia'
```

The vendoring script rewrites the package's base64 sprites to self-hosted files under `static/css/mako/sprites/`, keeping the site's CSP at `style-src 'self'` / no `data:` images. `static/css/mako/VERSION` records the pinned version and a checksum of the generated stylesheet.

JavaScript tests (jsdom + Vitest) live in `iplayed_ssg/tests-js/`:

```sh
cd iplayed_ssg
nix-shell -p nodejs_22 --run 'npm test'
```

Python contract tests run from the repository root: `.venv/bin/python -m pytest` (or `uv run pytest`).

## Canonical host

The site has exactly one canonical host: **`https://iplayed.nikolasmoya.com`** — the
subdomain pinned by the `CNAME` file at the repository root and by
`iplayed_ssg/static/CNAME` (which the deploy copies into the `gh-pages` branch, so
GitHub Pages serves the site on that subdomain).

`base_url` in `iplayed_ssg/config.toml` is set to that host, and every absolute URL the
build emits derives from it: the nav menu and game links (`get_url()` / `permalink`),
`<link rel="canonical">`, `og:url`, the `<loc>` values in `sitemap.xml`, the permalinks
in the search index, and the `Sitemap:` line of the generated `robots.txt`. Static
assets and the dashboard's data URLs are same-origin: the templates strip only the
scheme and host from `get_url()`, keeping any configured base path (for example
`/iplayed/css/style.css` and `/iplayed/completions.json`). They therefore load from
whichever origin serves the page while still working on project-page subpaths.
There is no mixed-host output: links, canonical, `og:url`, sitemap and robots all
name the same host.

The apex path `https://nikolasmoya.com/iplayed/` is **non-canonical**. GitHub Pages
cannot issue a redirect for it from this repository (the apex site is served from a
separate repository), so the redirect is configured where that host is served: the apex
site (or the DNS/CDN in front of it) should answer `https://nikolasmoya.com/iplayed/…`
with a permanent `301` redirect to `https://iplayed.nikolasmoya.com/…`. Because
canonical, `og:url`, sitemap and robots point only at the subdomain, search engines
consolidate all indexing and ranking signals on the canonical host.

`tests/test_canonical_host.py` locks this contract: `base_url` must equal the host in
the `CNAME` files, no template or content file may hardcode either host, and (after
`zola build`) the generated `public/` output must contain no URL on any other
`nikolasmoya.com` host.

## Canonical trailing-slash URLs

Every page of the site is emitted as `<path>/index.html`, so the canonical URL of a
page always ends with a trailing slash: `/games/`, `/games/factorio/`, `/platforms/`,
and the bare origin `/` for the home page. The non-slash variants (`/games`,
`/games/factorio`) are duplicates that search engines could index separately, so:

- every internal link the templates generate uses the slash form — `get_url(...)`
  calls for page paths pass `trailing_slash=true` (the nav `main_menu` entries in
  `iplayed_ssg/config.toml` all set it, and `partials/menu.html` defaults to it),
  and `permalink` / `get_taxonomy_url()` values already end with `/`;
- the logo and 404 "home" links use `get_url(path="", trailing_slash=true)` because
  `get_url(path="/")` would emit the bare origin without the slash;
- the dashboard's game links are built in `static/js/stats-dashboard.js` from the
  `data-games-base-url` attribute, which `templates/index.html` renders through
  `assets::site_url(path='games', trailing_slash=true)` → `/iplayed/games/`
  (or `/games/` when the site is hosted at the domain root).

GitHub Pages cannot be configured from this repository (no `_redirects` / `.htaccess`
support), but it already answers a request for a directory path without the slash —
`/games` for `games/index.html` — with a permanent `301` redirect to the slash form,
so no in-repo redirect file is needed. On any other host, the per-page
`<link rel="canonical">` (rendered from `current_url` in `templates/base.html`) and
`og:url` consolidate the signals on the slash URL; they are emitted on every rendered
page and always end with `/`, as do the `sitemap.xml` `<loc>` values and the search
index permalinks.

`tests/test_trailing_slash.py` locks this contract: no template emits a page link
without `trailing_slash`, and (after `zola build`) no generated `href`, canonical,
`og:url`, sitemap `<loc>`, or search-index permalink points at a non-slash URL.

## Percent-encoded sitemap URLs

`sitemap.xml` is rendered by the custom `iplayed_ssg/templates/sitemap.xml`, which
overrides Zola's built-in sitemap template (that one emits permalinks verbatim).
The custom template splits each entry's permalink into the canonical origin
(`get_url(path="")` → `base_url`) and its path, and percent-encodes the path with
Tera's `urlencode` filter before rendering `<loc>`. This matters because taxonomy
terms keep spaces in their page paths — the `flags` taxonomy uses
`slugify = "safe"`, so the term "all achievements unlocked" is generated at
`/flags/all achievements unlocked/` — and a raw space is not allowed in a sitemap
`<loc>` URL (sitemaps.org protocol / RFC 3986). The sitemap therefore lists it as
`https://iplayed.nikolasmoya.com/flags/all%20achievements%20unlocked/`, and the
encoded URL serves the same generated page
(`public/flags/all achievements unlocked/index.html`).

`tests/test_sitemap_encoding.py` locks this contract: it regenerates the site in a
throwaway copy of `iplayed_ssg` (game markdown generated from a flagged completion
via `completions_to_markdown`, then `zola build`) and asserts that the sitemap
parses as valid XML, that every `<loc>` contains only URL-legal, percent-encoded
characters (no raw spaces), and that every `<loc>` percent-decodes to a page that
was actually generated in `public/`.

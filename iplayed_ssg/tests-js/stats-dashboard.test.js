/**
 * Tests for static/js/stats-dashboard.js.
 *
 * The fixture mirrors templates/index.html: a `[data-stats-root]` section
 * with `data-completions-url` / `data-games-base-url` and every element id
 * the script queries. `fetch` is mocked with a small completions.json
 * payload (same shape as iplayed_cli/data/completions.json) and a global
 * `Chart` constructor is stubbed.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { runScript, setBody, click, readScript, listScripts } from './helpers.js';

/** Minimal Chart.js stub: records instances, exposes the mutable defaults the script sets. */
function installFakeChart() {
  class FakeChart {
    constructor(el, config) {
      this.el = el;
      this.config = config;
      FakeChart.instances.push(this);
    }
  }
  FakeChart.instances = [];
  FakeChart.defaults = { color: '', font: {}, plugins: { tooltip: {} } };
  window.Chart = FakeChart;
  return FakeChart;
}

function statsFixture({ completionsUrl = '/completions.json', gamesBaseUrl = '/games/' } = {}) {
  return `
  <section class="stats content" data-stats-root${completionsUrl ? ` data-completions-url="${completionsUrl}"` : ''}${
    gamesBaseUrl ? ` data-games-base-url="${gamesBaseUrl}"` : ''
  }>
    <div class="stats-dashboard">
      <h2>Time played <span id="hoursPlayedRange" class="stats-card__range"></span></h2>
      <div id="hoursPlayedDisplay">
        <span id="hoursCell">—</span>
        <span id="gamesMonthsCell">—</span>
        <span id="avgPerMonthCell">—</span>
      </div>
      <div id="recentCompletions" class="stats-list"></div>
      <div id="year-controls" hidden>
        <button id="previous-year"></button><output id="completion-year"></output><button id="next-year"></button>
      </div>
      <div id="monthly-heatmap"></div>
      <dialog id="month-detail"><h3 id="month-title"></h3><ul id="month-games"></ul></dialog>
      <div id="platformHistogram"><div class="mako-chart-area"></div><div class="mako-chart-xaxis"></div></div>
      <div id="ratingHistogram"><div class="mako-chart-area"></div><div class="mako-chart-xaxis"></div></div>
      <canvas id="genreComparison"></canvas>
      <table><tbody id="topGamesByGenre"></tbody></table>
    </div>
  </section>`;
}

const COMPLETIONS = [
  {
    game: { slug: 'celeste', name: 'Celeste', cover: { url: 'https://img.test/celeste.jpg' }, genres: [{ name: 'Platformer' }] },
    completion: { last_played_at: '2024-01-15', is_complete: true, hours_played: 10, rating: 9, played_platforms: [{ name: 'PC' }] },
  },
  {
    game: { slug: 'hollow-knight', name: 'Hollow Knight', genres: [{ name: 'Metroidvania' }] },
    completion: { last_played_at: '2024-01-20', is_complete: true, hours_played: 5, rating: null, played_platforms: [{ name: 'PC' }, { name: 'Switch' }] },
  },
  {
    game: { slug: 'mario-odyssey', name: 'Super Mario Odyssey', genres: [{ name: 'Platformer' }] },
    completion: { last_played_at: '2024-02-05', is_complete: true, hours_played: 3, rating: 10, played_platforms: [{ name: 'Switch' }] },
  },
  {
    game: { slug: 'zelda-totk', name: 'Zelda: Tears of the Kingdom', genres: [{ name: 'Adventure' }] },
    completion: { last_played_at: '2025-03-10', is_complete: true, hours_played: 20, rating: 8, played_platforms: [{ name: 'Switch' }] },
  },
];

function mockFetch(payload, { ok = true, status = 200 } = {}) {
  const fetchMock = vi.fn().mockResolvedValue({ ok, status, json: async () => payload });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

async function setup({ payload = COMPLETIONS, fixture = statsFixture() } = {}) {
  setBody(fixture);
  const drawer = document.getElementById('month-detail');
  drawer.showModal = () => { drawer.open = true; }; // jsdom lacks showModal
  const fetchMock = mockFetch(payload);
  runScript('stats-dashboard.js');
  await vi.waitFor(() => expect(document.getElementById('gamesMonthsCell').textContent).not.toBe('—'));
  const el = (id) => document.getElementById(id);
  return {
    fetchMock,
    total: el('hoursPlayedDisplay'),
    hoursCell: el('hoursCell'),
    gamesMonthsCell: el('gamesMonthsCell'),
    avgPerMonthCell: el('avgPerMonthCell'),
    rangeEl: el('hoursPlayedRange'),
    previous: el('previous-year'), next: el('next-year'), year: el('completion-year'),
    heatmap: el('monthly-heatmap'),
    monthDetail: el('month-detail'),
    topList: el('topGamesByGenre'),
    recentList: el('recentCompletions'),
  };
}

describe('stats-dashboard.js', () => {
  beforeEach(() => {
    installFakeChart();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    delete window.Chart;
    document.documentElement.style.removeProperty('--text-color');
  });

  it('fetches the completions URL from data-completions-url', async () => {
    const { fetchMock } = await setup();
    expect(fetchMock).toHaveBeenCalledWith('/completions.json', { cache: 'no-cache' });
  });

  it('aggregates totals, average per month and the period label into the range element', async () => {
    const { hoursCell, gamesMonthsCell, avgPerMonthCell, rangeEl } = await setup();
    // 10 + 5 + 3 + 20 = 38 h; 38 / 24 = 1.5833... -> "1.6" days
    expect(hoursCell.textContent).toBe('38 hours (1.6 days)');
    expect(gamesMonthsCell.textContent).toBe('4');
    // Jan 2024 .. Mar 2025 -> 15 months covered; 4 / 15 = 0.2666 -> "0.27"
    expect(avgPerMonthCell.textContent).toBe('0.27');
    // period label "2024–2025" (en dash) -> "from START to END"
    expect(rangeEl.textContent).toBe('from 2024 to 2025');
  });

  it('renders "since YEAR" when all completions are in one year', async () => {
    const payload = [
      { game: { slug: 'a', name: 'A', genres: [{ name: 'RPG' }] }, completion: { last_played_at: '2024-06-01', hours_played: 4, rating: 5, played_platforms: [{ name: 'PC' }] } },
      { game: { slug: 'b', name: 'B', genres: [{ name: 'RPG' }] }, completion: { last_played_at: '2024-08-01', hours_played: 6, rating: null, played_platforms: [{ name: 'PC' }] } },
    ];
    const { rangeEl, avgPerMonthCell } = await setup({ payload });
    expect(rangeEl.textContent).toBe('since 2024');
    // Jun..Aug 2024 -> 3 months; 2 / 3 = 0.6666 -> "0.67"
    expect(avgPerMonthCell.textContent).toBe('0.67');
  });

  it('starts on the latest year and navigates within the available years', async () => {
    const { previous, next, year, heatmap, monthDetail } = await setup();
    expect(year.textContent).toBe('2025');
    expect(next.disabled).toBe(true);
    expect(heatmap.children).toHaveLength(12);
    expect(heatmap.children[2].getAttribute('aria-label')).toBe('March 2025: 1 completion');
    click(previous);
    expect(year.textContent).toBe('2024');
    expect(previous.disabled).toBe(true);
    expect(heatmap.children[0].getAttribute('aria-label')).toBe('January 2024: 2 completions');
    click(next);
    expect(year.textContent).toBe('2025');
    expect(monthDetail.open).toBe(false);
  });

  it('shows only completed games in the monthly drawer, including beyond the recent five', async () => {
    const unfinished = { ...COMPLETIONS[3], completion: { ...COMPLETIONS[3].completion, is_complete: false } };
    const january = { ...COMPLETIONS[1], completion: { ...COMPLETIONS[1].completion, is_complete: false } };
    const payload = [...Array(6).fill(COMPLETIONS[0]), ...Array(3).fill(COMPLETIONS[2]), unfinished, january];
    const { year, heatmap, monthDetail, recentList } = await setup({ payload });
    expect(year.textContent).toBe('2024');
    expect(heatmap.children[0].querySelector('.mako-badge').textContent).toBe('6');
    expect(heatmap.children[1].querySelector('.mako-badge').textContent).toBe('3');
    expect(recentList.children).toHaveLength(5);
    expect(recentList.textContent).not.toContain(unfinished.game.name);
    click(heatmap.children[0]);
    expect(monthDetail.open).toBe(true);
    expect(monthDetail.querySelector('h3').textContent).toBe('January 2024');
    expect(monthDetail.querySelectorAll('li')).toHaveLength(6);
    expect(monthDetail.querySelector('a').getAttribute('href')).toBe('/games/celeste/');
    expect(monthDetail.querySelector('time')).toBeNull();
    expect(recentList.querySelectorAll('time')).toHaveLength(5);
    monthDetail.open = false;
    click(heatmap.children[5]);
    expect(monthDetail.querySelector('h3').textContent).toBe('June 2024');
    expect(monthDetail.textContent).toContain('No completions this month.');
    expect(monthDetail.querySelector('a')).toBeNull();
  });

  it('preserves partial dates and only counts known months in monthly statistics', async () => {
    const payload = ['2024', '2024-06', '2024-06-01'].map(last_played_at => ({
      game: COMPLETIONS[0].game, completion: { last_played_at, is_complete: true },
    }));
    const { recentList, heatmap, avgPerMonthCell, gamesMonthsCell } = await setup({ payload });
    const times = Array.from(recentList.querySelectorAll('time'));
    expect(times.map(t => t.dateTime)).toEqual(['2024-06-01', '2024-06', '2024']);
    expect(times.map(t => t.textContent)).toEqual(['Jun 1, 2024', 'Jun 2024', '2024']);
    expect(gamesMonthsCell.textContent).toBe('3');
    expect(avgPerMonthCell.textContent).toBe('2');
    expect(heatmap.children[5].querySelector('.mako-badge').textContent).toBe('2');
  });

  it('renders recent completions newest-first with permalinks from data-games-base-url', async () => {
    const { recentList } = await setup();
    const rows = Array.from(recentList.children);
    expect(rows.length).toBe(4);
    const links = rows.map((r) => r.querySelector('a.stats-list__game-link'));
    expect(links[0].textContent).toBe('Zelda: Tears of the Kingdom');
    expect(links[0].getAttribute('href')).toBe('/games/zelda-totk/');
    expect(links.map((l) => l.getAttribute('href'))).toEqual([
      '/games/zelda-totk/',
      '/games/mario-odyssey/',
      '/games/hollow-knight/',
      '/games/celeste/',
    ]);
    // Hollow Knight has no cover -> placeholder with the first letter
    expect(rows[2].querySelector('.stats-list__cover--placeholder').textContent).toBe('H');
    // Celeste has a cover image
    expect(rows[3].querySelector('.stats-list__cover img').getAttribute('src')).toBe('https://img.test/celeste.jpg');
  });

  it('renders the top played game per genre, sorted by hours', async () => {
    const { topList } = await setup();
    const rows = Array.from(topList.children);
    expect(rows.length).toBe(3);
    expect(rows[0].querySelector('.stats-list__genre').textContent).toBe('Adventure');
    expect(rows[0].querySelector('.stats-list__game-link').textContent).toBe('Zelda: Tears of the Kingdom');
    expect(rows[0].querySelector('.stats-list__hours').textContent).toBe('20 h');
    // Platformer: Celeste (10 h) beats Mario Odyssey (3 h)
    expect(rows[1].querySelector('.stats-list__genre').textContent).toBe('Platformer');
    expect(rows[1].querySelector('.stats-list__game-link').textContent).toBe('Celeste');
  });

  it('counts only completed games per platform and sorts totals in descending order', async () => {
    delete window.Chart;
    const unfinished = { ...COMPLETIONS[0], completion: { ...COMPLETIONS[0].completion, is_complete: false } };
    const { gamesMonthsCell } = await setup({ payload: [...COMPLETIONS, unfinished] });
    expect(gamesMonthsCell.textContent).toBe('5');
    const plot = document.getElementById('platformHistogram');
    expect([...plot.querySelectorAll('.mako-chart-label')].map(el => el.textContent)).toEqual(['Switch', 'PC']);
    expect([...plot.querySelectorAll('.mako-chart-value')].map(el => el.textContent)).toEqual(['3', '2']);
  });

  it('shows ratings from 10 to 1 and Unrated, with green bars only for nonzero counts', async () => {
    delete window.Chart;
    await setup();
    const plot = document.getElementById('ratingHistogram');
    expect([...plot.querySelectorAll('.mako-chart-label')].map(el => el.textContent))
      .toEqual(['10', '9', '8', '7', '6', '5', '4', '3', '2', '1', 'Unrated']);
    expect([...plot.querySelectorAll('.mako-chart-value')].map(el => Number(el.textContent)))
      .toEqual([1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1]);
    expect(plot.querySelectorAll('.mako-chart-fill--mp')).toHaveLength(4);
  });

  it('creates the genre chart through the Chart stub', async () => {
    await setup();
    expect(window.Chart.instances.length).toBe(1);
    const genre = window.Chart.instances.find((c) => c.config.type === 'bubble');
    expect(genre.config.data.datasets[0].data.length).toBe(3);
    // Chart defaults are configured by the script
    expect(window.Chart.defaults.plugins.tooltip.backgroundColor).toBe('rgba(0, 0, 0, 0.85)');
  });

  it('still renders the heatmap when Chart is undefined', async () => {
    delete window.Chart;
    const { heatmap, hoursCell } = await setup();
    expect(heatmap.children.length).toBe(12);
    expect(hoursCell.textContent).toBe('38 hours (1.6 days)');
  });

  it('handles an empty completions payload', async () => {
    const { heatmap, hoursCell, gamesMonthsCell, avgPerMonthCell, rangeEl } = await setup({ payload: [] });
    expect(heatmap.textContent).toBe('No completion data available yet.');
    expect(hoursCell.textContent).toBe('0 hours (0 days)');
    expect(gamesMonthsCell.textContent).toBe('0');
    expect(avgPerMonthCell.textContent).toBe('0');
    expect(rangeEl.textContent).toBe('');
  });

  it('shows an error state when fetch fails', async () => {
    setBody(statsFixture());
    const fetchMock = mockFetch(null, { ok: false, status: 500 });
    runScript('stats-dashboard.js');
    await vi.waitFor(() => {
      expect(document.getElementById('monthly-heatmap').textContent).toBe('Unable to load statistics right now.');
    });
    expect(document.getElementById('hoursPlayedRange').textContent).toContain('Failed to load stats (500)');
    expect(document.getElementById('hoursPlayedDisplay').textContent).toBe('');
    expect(fetchMock).toHaveBeenCalled();
  });

  it('does nothing when [data-stats-root] is missing', async () => {
    setBody('<main>No stats here</main>');
    const fetchMock = mockFetch(COMPLETIONS);
    runScript('stats-dashboard.js');
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('does nothing when data-completions-url is missing', async () => {
    setBody(statsFixture({ completionsUrl: null }));
    const fetchMock = mockFetch(COMPLETIONS);
    runScript('stats-dashboard.js');
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(fetchMock).not.toHaveBeenCalled();
  });

  describe('XSS-safe DOM building', () => {
    beforeEach(() => {
      delete window.__pwned;
    });

    // A game name / genre name that would execute if it were ever parsed as HTML.
    const XSS_NAME = '<img src=x onerror="window.__pwned=1"><script>window.__pwned=1</script>';
    const XSS_GENRE = '<b onmouseover="window.__pwned=1">Evil Genre</b>';
    const XSS_COMPLETIONS = [
      {
        game: {
          slug: 'evil-game',
          name: XSS_NAME,
          cover: { url: 'https://img.test/evil.jpg' },
          genres: [{ name: XSS_GENRE }],
        },
        completion: { last_played_at: '2024-05-10', is_complete: true, hours_played: 2, rating: 8, played_platforms: [{ name: 'PC' }] },
      },
    ];

    it('assigns no innerHTML anywhere in static/js', () => {
      for (const file of listScripts()) {
        const src = readScript(file);
        expect(src, `${file} must not assign innerHTML`).not.toMatch(/\.innerHTML\s*=(?!=)/);
      }
    });

    it('renders game names in the month detail as text, never as markup', async () => {
      const { heatmap, monthDetail } = await setup({ payload: XSS_COMPLETIONS });
      click(heatmap.children[4]);
      expect(monthDetail.querySelector('h3').textContent).toBe('May 2024');
      expect(monthDetail.querySelector('a.stats-list__game-link').textContent).toBe(XSS_NAME);
      expect(monthDetail.querySelectorAll('img[onerror], script, iframe, svg, b')).toHaveLength(0);
      expect(window.__pwned).toBeUndefined();
    });

    it('renders genre and game names in the top-by-genre list as text', async () => {
      const { topList } = await setup({ payload: XSS_COMPLETIONS });
      const genreEl = topList.querySelector('.stats-list__genre');
      expect(genreEl.textContent).toBe(XSS_GENRE);
      expect(genreEl.childElementCount).toBe(0);
      const link = topList.querySelector('a.stats-list__game-link');
      expect(link.textContent).toBe(XSS_NAME);
      expect(link.childElementCount).toBe(0);
      expect(topList.querySelectorAll('img, script, b').length).toBe(0);
      expect(window.__pwned).toBeUndefined();
    });

    it('renders recent completion names as text and keeps the cover alt/src as properties', async () => {
      const { recentList } = await setup({ payload: XSS_COMPLETIONS });
      const link = recentList.querySelector('a.stats-list__game-link');
      expect(link.textContent).toBe(XSS_NAME);
      expect(link.childElementCount).toBe(0);
      expect(link.getAttribute('href')).toBe('/games/evil-game/');
      const img = recentList.querySelector('.stats-list__cover img');
      expect(img.getAttribute('src')).toBe('https://img.test/evil.jpg');
      expect(img.getAttribute('alt')).toBe(`Cover art for ${XSS_NAME}`);
      expect(recentList.querySelectorAll('img[onerror], script, b').length).toBe(0);
      expect(window.__pwned).toBeUndefined();
    });

    it('never turns a malicious slug into a javascript: href', async () => {
      const payload = [
        {
          game: { slug: 'javascript:alert(1)', name: 'Sneaky', genres: [{ name: 'RPG' }] },
          completion: { last_played_at: '2024-05-10', is_complete: true, hours_played: 1, rating: null, played_platforms: [{ name: 'PC' }] },
        },
      ];
      const { recentList, topList } = await setup({ payload });
      const links = [...recentList.querySelectorAll('a.stats-list__game-link'), ...topList.querySelectorAll('a.stats-list__game-link')];
      expect(links.length).toBe(2);
      for (const link of links) {
        // the permalink is always gamesBaseUrl + slug + '/', resolved against
        // the page URL, so the protocol can never be javascript:
        expect(link.getAttribute('href')).toBe('/games/javascript:alert(1)/');
        expect(link.protocol).not.toBe('javascript:');
      }
    });

    it('renders the empty states as paragraph elements with the same text', async () => {
      const { recentList, topList } = await setup({ payload: [] });
      expect(recentList.querySelector('p.stats-empty').textContent).toBe('No recent completions logged.');
      expect(topList.querySelector('p.stats-empty').textContent).toBe('No genre data yet.');
    });
  });
});

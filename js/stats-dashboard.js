(function () {
    'use strict';

    function initStatsDashboard() {
        const statsRoot = document.querySelector('[data-stats-root]');
        if (!statsRoot) {
            return;
        }

        const completionsUrl = statsRoot.dataset.completionsUrl;
        const gamesBaseUrl = statsRoot.dataset.gamesBaseUrl || '';

        if (!completionsUrl) {
            return;
        }

        const monthNames = ['January', 'February', 'March', 'April', 'May', 'June',
            'July', 'August', 'September', 'October', 'November', 'December'];
        const els = {
            total: document.getElementById('hoursPlayedDisplay'),
            hoursCell: document.getElementById('hoursCell'),
            gamesMonthsCell: document.getElementById('gamesMonthsCell'),
            avgPerMonthCell: document.getElementById('avgPerMonthCell'),
            rangeEl: document.getElementById('hoursPlayedRange'),
            yearControls: document.getElementById('year-controls'),
            heatmap: document.getElementById('monthly-heatmap'),
            monthDetail: document.getElementById('month-detail'),
            platformPlot: document.getElementById('platformHistogram'),
            ratingPlot: document.getElementById('ratingHistogram'),
            genreCanvas: document.getElementById('genreComparison'),
            topList: document.getElementById('topGamesByGenre'),
            recentList: document.getElementById('recentCompletions')
        };

        const charts = {};

        function readThemeColors() {
            const styles = getComputedStyle(document.documentElement);
            return {
                text: styles.getPropertyValue('--text-color').trim() || '#ffffff',
                accent: styles.getPropertyValue('--accent-color').trim() || '#ffa86a',
                background: styles.getPropertyValue('--background-color').trim() || '#211f1a',
                accentSoft: 'rgba(255, 168, 106, 0.6)',
                highlight: 'rgba(255, 153, 102, 0.9)',
                grid: 'rgba(255, 255, 255, 0.12)',
                tooltipBg: 'rgba(0, 0, 0, 0.85)'
            };
        }

        let themeColors = readThemeColors();

        if (typeof Chart !== 'undefined') {
            Chart.defaults.color = themeColors.text;
            Chart.defaults.font.family = '"Fira Code", Monaco, Consolas, "Ubuntu Mono", monospace';
            Chart.defaults.font.size = 12;
            Chart.defaults.plugins.tooltip.backgroundColor = themeColors.tooltipBg;
            Chart.defaults.plugins.tooltip.titleColor = themeColors.text;
            Chart.defaults.plugins.tooltip.bodyColor = themeColors.text;
        }

        const numberFormatter = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 });
        const avgFormatter = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
        const formatHours = (value) => `${numberFormatter.format(value)} h`;

        function updateTotals(totalHours, totalGames, monthsCovered, avgGamesPerMonth, periodLabel) {
            if (!els.hoursCell || !els.gamesMonthsCell || !els.avgPerMonthCell || !els.rangeEl) return;

            const totalDays = totalHours / 24;
            const hoursInThousands = totalHours >= 1000 ? numberFormatter.format(totalHours / 1000) + 'k' : numberFormatter.format(totalHours);

            // Cell 1: hours and equivalent in days
            els.hoursCell.textContent = `${hoursInThousands} hours (${numberFormatter.format(totalDays)} days)`;

            // Cell 2: games across months
            els.gamesMonthsCell.textContent = `${totalGames}`;

            // Cell 3: average games per month
            els.avgPerMonthCell.textContent = `${avgFormatter.format(avgGamesPerMonth)}`;

            // Range in header: show as "since START until END" or "since YEAR"
            if (periodLabel) {
                const parts = periodLabel.split('–');
                if (parts.length === 2) {
                    els.rangeEl.textContent = `from ${parts[0]} to ${parts[1]}`;
                } else {
                    els.rangeEl.textContent = `since ${periodLabel}`;
                }
            } else {
                els.rangeEl.textContent = '';
            }
        }

        function initDrawer(drawer) {
            async function dismiss() {
                if (!drawer.open || drawer.classList.contains('is-closing')) return;
                drawer.classList.add('is-closing');
                // Keep the dialog in the top layer until its slide-out finishes.
                await Promise.allSettled(drawer.getAnimations().map(animation => animation.finished));
                drawer.close();
                drawer.classList.remove('is-closing');
            }

            drawer.addEventListener('cancel', event => {
                event.preventDefault();
                dismiss();
            });
            drawer.addEventListener('click', event => {
                if (event.target !== drawer) return;
                const bounds = drawer.getBoundingClientRect();
                if (event.clientX < bounds.left || event.clientX > bounds.right ||
                    event.clientY < bounds.top || event.clientY > bounds.bottom) {
                    dismiss();
                }
            });
        }

        function renderMonths(year, months) {
            els.heatmap.replaceChildren();
            monthNames.forEach((month, index) => {
                const games = months[index] || [];
                const count = games.length;
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'mako-button mako-button--sm';
                button.setAttribute('aria-haspopup', 'dialog');
                button.setAttribute('aria-controls', 'month-detail');
                button.setAttribute('aria-label', `${month} ${year}: ${count} completion${count === 1 ? '' : 's'}`);
                button.textContent = month;
                if (count) {
                    const badge = document.createElement('span');
                    badge.className = 'mako-badge';
                    badge.textContent = count;
                    button.appendChild(badge);
                }
                button.addEventListener('click', () => {
                    document.getElementById('month-title').textContent = `${month} ${year}`;
                    renderCompletions(document.getElementById('month-games'), games, 'No completions this month.');
                    els.monthDetail.showModal();
                    els.monthDetail.scrollTop = 0;
                });
                els.heatmap.appendChild(button);
            });
        }

        function initYearControls(gamesByYearMonth) {
            if (!els.yearControls || !els.heatmap) return;
            const years = Object.keys(gamesByYearMonth).sort();
            if (!years.length) {
                els.heatmap.replaceChildren(createEmptyMessage('No completion data available yet.'));
                return;
            }
            initDrawer(els.monthDetail);
            const previous = document.getElementById('previous-year');
            const next = document.getElementById('next-year');
            const label = document.getElementById('completion-year');
            let index = years.length - 1;
            function displayYear() {
                const year = years[index];
                label.textContent = year;
                previous.disabled = index === 0;
                next.disabled = index === years.length - 1;
                renderMonths(year, gamesByYearMonth[year]);
            }
            previous.addEventListener('click', () => {
                index--;
                displayYear();
            });
            next.addEventListener('click', () => {
                index++;
                displayYear();
            });
            els.yearControls.hidden = false;
            displayYear();
        }

        function renderPlatformHistogram(platformCounts) {
            if (!els.platformPlot) return;
            const entries = Object.entries(platformCounts).sort((a, b) => {
                const diff = b[1] - a[1];
                return diff !== 0 ? diff : a[0].localeCompare(b[0]);
            });
            if (!entries.length) {
                els.platformPlot.replaceChildren(createEmptyState('platform data'));
                return;
            }
            const names = new Map([
                ['PlayStation', 'PS1'],
                ['Nintendo Switch', 'Switch'], ['Nintendo Switch 2', 'Switch 2'],
                ['Nintendo 64', 'N64'], ['Super Famicom', 'SFC'],
                ['Game Boy', 'GB'], ['Game Boy Advance', 'GBA'], ['Game Boy Color', 'GBC'],
                ['Xbox Series X|S', 'XSX|S'], ['Web browser', 'Web']
            ]);
            renderBars(els.platformPlot, entries, 'hp', platform =>
                names.get(platform) || platform.replace(/^PlayStation (\d+)$/, 'PS$1'));
        }

        function enableDragScroll(plot) {
            const updateCursor = () => plot.toggleAttribute('data-scrollable', plot.scrollWidth > plot.clientWidth);
            updateCursor();
            if (typeof ResizeObserver !== 'undefined') {
                new ResizeObserver(updateCursor).observe(plot);
            }

            plot.addEventListener('pointerdown', event => {
                if (event.pointerType !== 'mouse' || event.button !== 0 || plot.scrollWidth <= plot.clientWidth) return;
                const startX = event.clientX;
                const startScroll = plot.scrollLeft;
                plot.setPointerCapture(event.pointerId);

                function drag(move) {
                    if (move.pointerId === event.pointerId) {
                        plot.scrollLeft = startScroll + startX - move.clientX;
                    }
                }

                plot.addEventListener('pointermove', drag);
                plot.addEventListener('lostpointercapture', () => {
                    plot.removeEventListener('pointermove', drag);
                }, { once: true });
            });
        }

        function renderBars(plot, entries, fill, formatLabel = name => name) {
            const area = plot.querySelector('.mako-chart-area');
            const axis = plot.querySelector('.mako-chart-xaxis');
            const maximum = Math.max(...entries.map(([, count]) => count));
            entries.forEach(([name, count]) => {
                const column = document.createElement('div');
                column.className = 'mako-chart-col';
                column.setAttribute('role', 'listitem');
                column.title = `${name}: ${count}`;
                column.setAttribute('aria-label', column.title);

                const value = document.createElement('span');
                value.className = 'mako-chart-value';
                value.textContent = count;
                column.appendChild(value);
                if (count) {
                    const bar = document.createElement('span');
                    bar.className = `mako-chart-bar mako-chart-fill--${fill}`;
                    bar.style.height = `${85 * count / maximum}%`;
                    column.appendChild(bar);
                }
                area.appendChild(column);

                const label = document.createElement('span');
                label.className = 'mako-chart-label';
                label.textContent = formatLabel(name);
                label.title = name;
                axis.appendChild(label);
            });
            enableDragScroll(plot);
        }

        function renderRatingHistogram(ratingCounts) {
            if (!els.ratingPlot) return;
            const labels = ['10', '9', '8', '7', '6', '5', '4', '3', '2', '1', 'Unrated'];
            const entries = labels.map(label => [label, ratingCounts[label] || 0]);
            if (!entries.some(([, count]) => count)) {
                els.ratingPlot.replaceChildren(createEmptyState('ratings'));
                return;
            }
            renderBars(els.ratingPlot, entries, 'mp');
        }

        function renderGenreComparison(genreCounts, genreHours) {
            if (!els.genreCanvas || typeof Chart === 'undefined') {
                return;
            }
            const genres = Array.from(new Set([
                ...Object.keys(genreCounts),
                ...Object.keys(genreHours)
            ]));
            if (!genres.length) {
                els.genreCanvas.replaceWith(createEmptyState('genre breakdowns'));
                return;
            }

            const points = genres.map((genre) => {
                const completions = genreCounts[genre] || 0;
                const hours = genreHours[genre] || 0;
                const avgHours = completions ? hours / completions : 0;
                return {
                    genre,
                    completions,
                    hours,
                    avgHours
                };
            }).filter((point) => point.completions > 0 || point.hours > 0);

            if (!points.length) {
                els.genreCanvas.replaceWith(createEmptyState('genre breakdowns'));
                return;
            }

            const maxAverageHours = Math.max(...points.map((point) => point.avgHours), 1);
            const radiusForAverage = (avgHours) => {
                const minRadius = 6;
                const maxRadius = 28;
                const scale = (avgHours / maxAverageHours) || 0;
                return minRadius + scale * (maxRadius - minRadius);
            };

            const dataset = points.map((point) => {
                const plottedCompletions = point.completions > 0 ? point.completions : 1;
                const plottedHours = point.hours > 0 ? point.hours : 0.1;
                return {
                    x: plottedCompletions,
                    y: plottedHours,
                    r: radiusForAverage(point.avgHours),
                    genre: point.genre,
                    completions: point.completions,
                    hours: point.hours,
                    avgHours: point.avgHours
                };
            });

            const maxHours = Math.max(...points.map((point) => point.hours), 0);
            const maxCompletions = Math.max(...points.map((point) => point.completions), 0);
            const suggestedMaxHours = Math.max(maxHours ? Math.ceil(maxHours * 1.15) : 1, 1);
            const suggestedMaxCompletions = Math.max(maxCompletions ? Math.ceil(maxCompletions * 1.15) : 1, 1);

            charts.genre = new Chart(els.genreCanvas, {
                type: 'bubble',
                data: {
                    datasets: [
                        {
                            label: 'Genre dedication',
                            data: dataset,
                            backgroundColor: themeColors.accentSoft,
                            borderColor: themeColors.accent,
                            borderWidth: 1.5
                        }
                    ]
                },
                options: {
                    responsive: true,
                    interaction: { mode: 'nearest', intersect: true },
                    scales: {
                        x: {
                            type: 'logarithmic',
                            title: {
                                display: true,
                                text: 'Completions'
                            },
                            min: 0.8,
                            suggestedMax: suggestedMaxCompletions,
                            ticks: {
                                color: themeColors.text,
                                callback: (value) => numberFormatter.format(value)
                            },
                            grid: { color: themeColors.grid, drawBorder: false }
                        },
                        y: {
                            type: 'logarithmic',
                            title: {
                                display: true,
                                text: 'Hours played'
                            },
                            min: 1,
                            suggestedMax: suggestedMaxHours,
                            ticks: {
                                color: themeColors.text,
                                callback: (value) => formatHours(value)
                            },
                            grid: { color: themeColors.grid, drawBorder: false }
                        }
                    },
                    plugins: {
                        tooltip: {
                            callbacks: {
                                title(context) {
                                    const raw = context[0]?.raw;
                                    return raw?.genre || 'Genre';
                                },
                                label(context) {
                                    const raw = context.raw || {};
                                    const details = [];
                                    if (Number.isFinite(raw.completions)) {
                                        details.push(`Completions: ${raw.completions}`);
                                    }
                                    if (Number.isFinite(raw.hours)) {
                                        details.push(`Hours: ${formatHours(raw.hours)}`);
                                    }
                                    if (Number.isFinite(raw.avgHours) && raw.avgHours > 0) {
                                        details.push(`Avg hours/game: ${numberFormatter.format(raw.avgHours)}`);
                                    }
                                    return details;
                                }
                            }
                        },
                        legend: {
                            display: false
                        }
                    }
                }
            });
        }

        function renderCompletions(list, entries, emptyMessage, { showDate = false } = {}) {
            if (!list) {
                return;
            }
            list.replaceChildren();
            if (!entries.length) {
                const item = document.createElement('li');
                item.appendChild(createEmptyMessage(emptyMessage));
                list.appendChild(item);
                return;
            }

            entries.forEach((entry) => {
                const row = document.createElement('li');
                row.className = 'mako-list-item';

                const coverEl = document.createElement(entry.cover && entry.permalink ? 'a' : 'span');
                if (entry.cover && entry.permalink) {
                    coverEl.href = entry.permalink;
                    coverEl.tabIndex = -1;
                }
                coverEl.className = 'stats-list__cover mako-avatar mako-avatar--sm';
                if (entry.cover) {
                    const img = document.createElement('img');
                    img.className = 'mako-avatar-image';
                    img.src = entry.cover;
                    img.alt = `Cover art for ${entry.name}`;
                    img.loading = 'lazy';
                    img.decoding = 'async';
                    coverEl.appendChild(img);
                } else {
                    coverEl.classList.add('stats-list__cover--placeholder', 'mako-avatar-fallback');
                    coverEl.textContent = (entry.name || '?').charAt(0).toUpperCase();
                    coverEl.setAttribute('aria-hidden', 'true');
                }

                row.append(coverEl, createGameLink(entry));
                if (showDate) {
                    const dateEl = document.createElement('time');
                    dateEl.dateTime = entry.lastPlayedAt;
                    dateEl.textContent = entry.displayDate;
                    row.appendChild(dateEl);
                }
                list.appendChild(row);
            });
        }

        function createGameLink({ name, permalink }) {
            const game = document.createElement(permalink ? 'a' : 'span');
            if (permalink) game.href = permalink;
            game.textContent = name;
            game.className = 'stats-list__game-link';
            return game;
        }

        function renderTopGames(topGamesByGenre) {
            if (!els.topList) {
                return;
            }
            els.topList.replaceChildren();
            const entries = Object.entries(topGamesByGenre).sort(([genreA, infoA], [genreB, infoB]) => {
                const diff = (infoB?.hours || 0) - (infoA?.hours || 0);
                return diff !== 0 ? diff : genreA.localeCompare(genreB);
            });
            if (!entries.length) {
                const cell = els.topList.insertRow().insertCell();
                cell.colSpan = 3;
                cell.appendChild(createEmptyMessage('No genre data yet.'));
                return;
            }
            entries.forEach(([genre, info]) => {
                const row = els.topList.insertRow();
                const genreEl = row.insertCell();
                genreEl.className = 'stats-list__genre';
                genreEl.textContent = genre;
                row.insertCell().appendChild(createGameLink(info));
                const hoursEl = row.insertCell();
                hoursEl.className = 'stats-list__hours mako-table-num';
                hoursEl.textContent = formatHours(info.hours);
            });
        }

        function createEmptyMessage(message) {
            const note = document.createElement('p');
            note.className = 'stats-empty';
            note.textContent = message;
            return note;
        }

        function createEmptyState(label) {
            return createEmptyMessage(`No ${label} yet come back after logging more games.`);
        }

        async function loadStats() {
            try {
                const response = await fetch(completionsUrl, { cache: 'no-cache' });
                if (!response.ok) {
                    throw new Error(`Failed to load stats (${response.status})`);
                }
                const payload = await response.json();
                const completions = Array.isArray(payload) ? payload : [];

                const gamesByYearMonth = {};
                const platformCounts = {};
                const ratingCounts = {};
                const genreHoursCounts = {};
                const genreCounts = {};
                const topGamesByGenre = {};
                const completedGames = [];
                let totalHours = 0;
                let startYear = Infinity, endYear = -Infinity;
                let firstMonth = Infinity, lastMonth = -Infinity, gamesWithMonth = 0;

                completions.forEach((entry) => {
                    const completionInfo = entry?.completion;
                    const gameInfo = entry?.game;
                    if (!completionInfo || !gameInfo) {
                        return;
                    }
                    const date = completionInfo.last_played_at;
                    if (typeof date !== 'string' || !/^\d{4}(-\d{2}){0,2}$/.test(date)) return;
                    const [year, month, day] = date.split('-').map(Number);
                    if (!year || month === 0 || month > 12) return;
                    if (day !== undefined && (!day || day > new Date(year, month, 0).getDate())) return;
                    const hoursPlayed = Number(completionInfo.hours_played) || 0;
                    const gameName = gameInfo.name || 'Unknown game';

                    startYear = Math.min(startYear, year);
                    endYear = Math.max(endYear, year);
                    if (month) {
                        const index = year * 12 + month;
                        firstMonth = Math.min(firstMonth, index);
                        lastMonth = Math.max(lastMonth, index);
                        gamesWithMonth++;
                    }

                    const gamePermalink = gameInfo.slug ? `${gamesBaseUrl}${gameInfo.slug}/` : null;
                    const rawRating = completionInfo.rating;
                    const bucket = Number.isInteger(rawRating) && rawRating >= 1 && rawRating <= 10
                        ? rawRating : 'Unrated';
                    ratingCounts[bucket] = (ratingCounts[bucket] || 0) + 1;

                    (gameInfo.genres || []).forEach((genre) => {
                        const genreName = genre?.name || 'Unknown';
                        if (!topGamesByGenre[genreName] || hoursPlayed > topGamesByGenre[genreName].hours) {
                            topGamesByGenre[genreName] = { name: gameName, hours: hoursPlayed, permalink: gamePermalink };
                        }
                        genreCounts[genreName] = (genreCounts[genreName] || 0) + 1;
                        genreHoursCounts[genreName] = (genreHoursCounts[genreName] || 0) + hoursPlayed;
                    });

                    totalHours += hoursPlayed;

                    if (completionInfo.is_complete !== true) return;

                    completedGames.push({
                        name: gameName,
                        slug: gameInfo.slug,
                        lastPlayedAt: date,
                        year, month,
                        cover: gameInfo.cover?.url || null,
                        displayDate: month ? new Date(year, month - 1, day ?? 1).toLocaleDateString('en-US', {
                            year: 'numeric', month: 'short', day: day ? 'numeric' : undefined
                        }) : date,
                        permalink: gamePermalink
                    });

                    (completionInfo.played_platforms || []).forEach((platform) => {
                        const name = platform?.name
                            ?.replace(/^pc \(microsoft windows\)$/i, 'PC')
                            .replace(/^nintendo 3ds$/i, '3DS')
                            .replace(/^playstation portable$/i, 'PSP')
                            .replace(/^super nintendo entertainment system$/i, 'SNES')
                            .replace(/^nintendo entertainment system$/i, 'NES') || 'Unknown platform';
                        platformCounts[name] = (platformCounts[name] || 0) + 1;
                    });
                });

                completedGames.sort((a, b) => b.lastPlayedAt.localeCompare(a.lastPlayedAt));
                for (const game of completedGames) {
                    if (!game.month) continue;
                    const year = game.year;
                    const month = game.month - 1;
                    gamesByYearMonth[year] ??= {};
                    gamesByYearMonth[year][month] ??= [];
                    gamesByYearMonth[year][month].push(game);
                }
                const latestFive = completedGames.slice(0, 5);

                // Compute months covered (inclusive)
                const monthsCovered = gamesWithMonth ? lastMonth - firstMonth + 1 : 0;
                let periodLabel = null;
                if (startYear <= endYear) {
                    periodLabel = startYear === endYear ? `${startYear}` : `${startYear}–${endYear}`;
                }
                const avgGamesPerMonth = monthsCovered > 0 ? (gamesWithMonth / monthsCovered) : 0;

                renderCompletions(els.recentList, latestFive, 'No recent completions logged.', { showDate: true });
                updateTotals(totalHours, completions.length, monthsCovered, avgGamesPerMonth, periodLabel);
                initYearControls(gamesByYearMonth);
                renderPlatformHistogram(platformCounts);
                renderRatingHistogram(ratingCounts);
                renderGenreComparison(genreCounts, genreHoursCounts);
                renderTopGames(topGamesByGenre);
            } catch (error) {
                console.error(error);
                if (els.heatmap) {
                    els.heatmap.textContent = 'Unable to load statistics right now.';
                }
                if (els.total && els.rangeEl) {
                    els.total.textContent = '';
                    els.rangeEl.textContent = error.message;
                }
            }
        }

        loadStats();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initStatsDashboard, { once: true });
    } else {
        initStatsDashboard();
    }
})();

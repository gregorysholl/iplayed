(function () {
    'use strict';

    // Fallback when the listing does not carry data-page-size.
    var DEFAULT_PAGE_SIZE = 60;

    function initGamesSearch() {
        var input = document.querySelector('[data-games-search-input]');
        var status = document.querySelector('[data-games-search-status]');
        var counter = document.querySelector('[data-match-count]');
        var ratingChips = Array.from(document.querySelectorAll('[data-rating-chip]'));
        var listing = document.querySelector('[data-games-list]');
        var store = document.querySelector('template[data-games-list-store]');
        var pagination = document.querySelector('[data-games-pagination]');

        // Static lists keep their rows; search and pagination replace them.
        var ratingObserver;
        if (listing && typeof IntersectionObserver !== 'undefined') {
            ratingObserver = new IntersectionObserver(function (entries) {
                entries.forEach(function (entry) {
                    entry.target.toggleAttribute('data-rating-paused', !entry.isIntersecting);
                });
            });
            observeRatings();
        }

        function observeRatings() {
            if (!ratingObserver) return;
            ratingObserver.disconnect();
            listing.querySelectorAll('.mako-limit-text').forEach(function (score) {
                var row = score.parentElement;
                row.setAttribute('data-rating-paused', '');
                ratingObserver.observe(row);
            });
        }

        if (!input || !status) {
            return;
        }

        var liveCards = Array.from(document.querySelectorAll('[data-game-card]'));
        var storeCards = store ? Array.from(store.content.querySelectorAll('[data-game-card]')) : [];

        if (liveCards.length === 0 && storeCards.length === 0) {
            return;
        }

        // Windowed mode: the archive is larger than one page and its cards ship
        // inside an inert <template>, so only the visible page is rendered into
        // the live DOM while filtering still covers every card in the store.
        var windowed = Boolean(store && listing);
        var dataset = liveCards;
        var pageSize = DEFAULT_PAGE_SIZE;
        var page = 1;

        if (windowed) {
            // The listing precedes the store in the document, so document order
            // (live cards first, then the stored ones) is the archive order.
            dataset = liveCards.concat(storeCards);
            var parsedPageSize = parseInt(listing.getAttribute('data-page-size'), 10);
            if (!isNaN(parsedPageSize) && parsedPageSize > 0) {
                pageSize = parsedPageSize;
            }
        }

        var total = dataset.length;

        function readFilters() {
            var query = input.value.trim().toLowerCase();
            var activeChip = null;
            for (var i = 0; i < ratingChips.length; i++) {
                if (ratingChips[i].classList.contains('is-active')) {
                    activeChip = ratingChips[i];
                    break;
                }
            }
            var value = activeChip ? activeChip.value : '';
            var isUnrated = value === 'unrated';
            var exactRating = !isUnrated && value !== '' ? parseInt(value, 10) : NaN;
            var hasRatingFilter = value !== '';
            var suffixParts = [];
            if (query) {
                suffixParts.push('"' + query + '"');
            }
            if (hasRatingFilter) {
                suffixParts.push(isUnrated ? 'unrated' : 'rating ' + exactRating + '/10');
            }
            return {
                query: query,
                isUnrated: isUnrated,
                exactRating: exactRating,
                hasRatingFilter: hasRatingFilter,
                suffix: suffixParts.length ? ' for ' + suffixParts.join(' & ') : '',
            };
        }

        function cardMatches(card, filters) {
            var haystack = card.dataset.searchText || card.textContent.toLowerCase();
            var matchesQuery = !filters.query || haystack.indexOf(filters.query) !== -1;
            var ratingAttr = card.dataset.rating || '';
            var cardRating = Number(ratingAttr);
            var hasCardRating = ratingAttr.length > 0;
            var matchesRating = !filters.hasRatingFilter
                || (filters.isUnrated && !hasCardRating)
                || (!filters.isUnrated && hasCardRating && cardRating === filters.exactRating);
            return matchesQuery && matchesRating;
        }

        function renderPagination(totalPages) {
            if (!pagination) {
                return;
            }
            pagination.replaceChildren();
            pagination.hidden = totalPages <= 1;
            if (totalPages <= 1) {
                return;
            }
            var panel = document.createElement('div');
            panel.className = 'mako-window mako-window--compact';
            var ul = document.createElement('ul');
            ul.className = 'mako-pagination-list';
            var addButton = function (label, targetPage, options) {
                options = options || {};
                var li = document.createElement('li');
                var button = document.createElement('button');
                button.type = 'button';
                button.className = 'mako-pagination-btn';
                if (options.active) {
                    button.setAttribute('data-current', '');
                    button.setAttribute('aria-current', 'page');
                }
                button.textContent = label;
                button.setAttribute('aria-label', options.ariaLabel);
                if (options.step) {
                    button.classList.add('mako-pagination-btn--step');
                    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
                    svg.setAttribute('viewBox', '0 0 6 9');
                    svg.setAttribute('width', '9');
                    svg.setAttribute('height', '13');
                    svg.setAttribute('shape-rendering', 'crispEdges');
                    svg.setAttribute('aria-hidden', 'true');
                    var arrow = document.createElementNS(svg.namespaceURI, 'path');
                    arrow.setAttribute('fill', 'currentColor');
                    arrow.setAttribute('d', 'M0 0h1v1h1v1h1v1h1v1h1v1H4v1H3v1H2v1H1v1H0Z');
                    svg.appendChild(arrow);
                    if (options.step === 'prev') {
                        arrow.setAttribute('transform', 'translate(5 0) scale(-1 1)');
                        button.prepend(svg);
                    } else {
                        button.appendChild(svg);
                    }
                }
                if (options.disabled) {
                    button.disabled = true;
                }
                button.addEventListener('click', function () {
                    page = targetPage;
                    update();
                });
                li.appendChild(button);
                ul.appendChild(li);
            };
            addButton('Prev', page - 1, {
                step: 'prev',
                disabled: page <= 1,
                ariaLabel: 'Previous page',
            });
            // Keep the first and last pages and a moving three-page range.
            var pages;
            if (totalPages <= 7) {
                pages = Array.from({ length: totalPages }, function (_, index) { return index + 1; });
            } else {
                var middle = Math.max(4, Math.min(page, totalPages - 3));
                pages = [1, middle === 4 ? 2 : null, middle - 1, middle, middle + 1,
                    middle === totalPages - 3 ? totalPages - 1 : null, totalPages];
            }
            pages.forEach(function (p) {
                if (p === null) {
                    var ellipsis = document.createElement('li');
                    ellipsis.className = 'mako-pagination-ellipsis';
                    ellipsis.textContent = '...';
                    ul.appendChild(ellipsis);
                    return;
                }
                addButton(String(p), p, {
                    active: p === page,
                    ariaLabel: 'Page ' + p + ' of ' + totalPages,
                });
            });
            addButton('Next', page + 1, {
                step: 'next',
                disabled: page >= totalPages,
                ariaLabel: 'Next page',
            });
            panel.appendChild(ul);
            var summary = document.createElement('span');
            summary.className = 'mako-muted';
            summary.setAttribute('aria-live', 'polite');
            summary.textContent = 'Page ' + page + ' of ' + totalPages;
            pagination.append(panel, summary);
        }

        function renderWindow(matches) {
            var totalPages = Math.max(1, Math.ceil(matches.length / pageSize));
            if (page > totalPages) {
                page = totalPages;
            }
            if (page < 1) {
                page = 1;
            }
            var start = (page - 1) * pageSize;
            var visibleCards = matches.slice(start, start + pageSize);
            while (listing.firstChild) {
                listing.removeChild(listing.firstChild);
            }
            visibleCards.forEach(function (card) {
                var clone = card.cloneNode(true);
                clone.hidden = false;
                listing.appendChild(clone);
            });
            observeRatings();
            renderPagination(totalPages);
        }

        function update() {
            var filters = readFilters();
            var flags = dataset.map(function (card) {
                return cardMatches(card, filters);
            });
            var matches = [];
            dataset.forEach(function (card, i) {
                if (flags[i]) {
                    matches.push(card);
                }
            });

            if (windowed) {
                renderWindow(matches);
            } else {
                dataset.forEach(function (card, i) {
                    card.hidden = !flags[i];
                });
            }

            if (counter) {
                counter.textContent = matches.length;
            } else {
                status.textContent = 'Showing ' + matches.length + ' of ' + total + ' games' + filters.suffix;
            }
        }

        input.addEventListener('input', function () {
            page = 1;
            update();
        });
        ratingChips.forEach(function (chip) {
            chip.addEventListener('click', function () {
                ratingChips.forEach(function (c) {
                    var selected = c === chip;
                    c.classList.toggle('is-active', selected);
                    c.toggleAttribute('data-selected', selected);
                    c.setAttribute('aria-pressed', String(selected));
                });
                page = 1;
                update();
            });
        });

        update();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initGamesSearch, { once: true });
    } else {
        initGamesSearch();
    }
})();

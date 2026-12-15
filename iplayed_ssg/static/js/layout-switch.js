(function () {
    'use strict';

    const controls = document.querySelector('[data-layout-switch]');
    const games = document.querySelector('[data-games-list]');
    const terms = document.querySelector('[data-taxonomy-list]');
    if (!controls || (!games && !terms)) return;

    const buttons = controls.querySelectorAll('button[data-columns]');
    const desktop = window.matchMedia('(width > 684px)');

    function updateTerms() {
        const cards = desktop.matches && controls.querySelector('[data-pressed]').dataset.columns === '2';
        terms.classList.toggle('taxonomy-grid', cards);
        terms.classList.toggle('mako-window', !cards);
        terms.classList.toggle('mako-list', !cards);
        for (const link of terms.children) {
            link.classList.toggle('mako-list-item', !cards);
            link.classList.toggle('mako-window', cards);
            link.classList.toggle('mako-window--compact', cards);
        }
    }

    function selectLayout(button) {
        for (const option of buttons) {
            option.toggleAttribute('data-pressed', option === button);
            option.setAttribute('aria-pressed', String(option === button));
        }
        if (games) games.dataset.columns = button.dataset.columns;
        if (terms) updateTerms();
    }

    for (const button of buttons) {
        button.addEventListener('click', () => selectLayout(button));
    }
    if (terms) {
        selectLayout(controls.querySelector('[data-columns="2"]'));
        desktop.addEventListener('change', updateTerms);
    }
})();

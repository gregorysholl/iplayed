(function () {
    'use strict';

    const controls = document.querySelector('[data-layout-switch]');
    const games = document.querySelector('[data-games-list]');
    if (!controls || !games) return;

    const buttons = controls.querySelectorAll('button[data-columns]');

    function selectLayout(button) {
        for (const option of buttons) {
            option.toggleAttribute('data-pressed', option === button);
            option.setAttribute('aria-pressed', String(option === button));
        }
        games.dataset.columns = button.dataset.columns;
    }

    for (const button of buttons) {
        button.addEventListener('click', () => selectLayout(button));
    }
})();

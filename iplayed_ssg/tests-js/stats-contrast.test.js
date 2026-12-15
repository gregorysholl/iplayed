import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { it, expect } from 'vitest';

function channel(v) {
  const s = v / 255;
  return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
}
function luminance(rgb) {
  return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2]);
}
function contrast(l1, l2) {
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}
// The month buttons and their badges now use Materia UI's blue gradients.
it('keeps all three count colors above WCAG AA on the lightest gradient stop', () => {
  const css = readFileSync(resolve(import.meta.dirname, '../static/css/mako/mako.min.css'), 'utf8');
  const sample = document.body.appendChild(document.createElement('span'));
  function token(name) {
    sample.style.color = css.match(new RegExp(`--mako-${name}:([^;]+);`))[1];
    return luminance(getComputedStyle(sample).color.match(/\d+/g).map(Number));
  }
  const background = Math.max(...['win-tl', 'win-tr', 'win-bl', 'win-br'].map(token));
  for (const name of ['ink', 'ink-label', 'ink-yellow']) {
    expect(contrast(token(name), background), name).toBeGreaterThanOrEqual(4.5);
  }
  sample.remove();
});

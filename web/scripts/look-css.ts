// Writes the colour rules of src/app.css, between its GENERATED markers, from src/lib/look.ts.
// Run it after changing a table there: `npm run look`. A test fails if the two ever differ.
import { readFileSync, writeFileSync } from 'node:fs';
import { ACCENTS, ACCENT_COLORS, LOOKS, PEOPLE, PERSON_COLORS, SIGNALS, SURFACES, THEMES, type Theme } from '../src/lib/look.ts';

const file = new URL('../src/app.css', import.meta.url);
const START = '/*GENERATED-START*/';
const END = '/*GENERATED-END*/';

// With no choice made the page follows the device: light by default, dark when the device says so.
const where = (theme: Theme) => (theme === 'light' ? `:root:not([data-theme]),\n[data-theme='light']` : `[data-theme='dark']`);
const dark = (rules: string[]) => `@media (prefers-color-scheme: dark) {\n${rules.map((r) => '\t' + r.replaceAll('\n', '\n\t')).join('\n')}\n}`;

const out: string[] = [];
const rule = (selector: string, pairs: [string, string | number][]) =>
	`${selector} {\n${pairs.map(([k, v]) => `\t--${k}: ${v};`).join('\n')}\n}`;

const lines: Record<Theme, string[]> = { light: [], dark: [] };
for (const theme of THEMES) {
	const s = SURFACES.paper[theme];
	const a = ACCENT_COLORS.green[theme];
	const f = SIGNALS[theme];
	lines[theme].push(
		rule(where(theme), [
			['paper', s.paper], ['well', s.well], ['card', s.card], ['ink', s.ink], ['muted', s.muted], ['line', s.line], ['edge', s.edge],
			['accent', a.accent], ['accent-ink', a.accentInk],
			['soon', f.soon], ['soon-bg', f.soonBg], ['danger', f.danger], ['danger-bg', f.dangerBg], ['focus', f.focus]
		])
	);
}
// The other looks and accents only exist once a theme is chosen (the page always chooses one).
const chosen: Record<Theme, string[]> = { light: [], dark: [] };
for (const theme of THEMES) {
	for (const look of LOOKS.filter((l) => l !== 'paper')) {
		const s = SURFACES[look][theme];
		chosen[theme].push(
			rule(`[data-palette='${look}'][data-theme='${theme}']`, [
				['paper', s.paper], ['well', s.well], ['card', s.card], ['ink', s.ink], ['muted', s.muted], ['line', s.line], ['edge', s.edge]
			])
		);
	}
	for (const accent of ACCENTS.filter((x) => x !== 'green')) {
		const a = ACCENT_COLORS[accent][theme];
		chosen[theme].push(
			rule(`[data-accent='${accent}'][data-theme='${theme}']`, [
				['accent', a.accent], ['accent-ink', a.accentInk], ['done-mix', `${a.doneMix}%`]
			])
		);
	}
}
out.push(lines.light.join('\n'), dark(lines.dark.map((r) => r.replace(where('dark'), ':root:not([data-theme])'))), lines.dark.join('\n'));
out.push(...THEMES.flatMap((t) => chosen[t]));

// Person colours and the accent dots, drawn the same whichever accent is chosen.
const swatch = (theme: Theme) => [
	...PERSON_COLORS.map((c) => `.pc-${c} { --pbg: ${PEOPLE[theme][c].bg}; --pfg: ${PEOPLE[theme][c].fg}; }`),
	...ACCENTS.map((a) => `.a-${a} { background: ${ACCENT_COLORS[a][theme].accent}; }`)
];
const under = (prefix: string, rules: string[]) => rules.map((r) => `${prefix} ${r}`);
out.push(under(`:root:not([data-theme])`, swatch('light')).join('\n'));
out.push(dark(under(`:root:not([data-theme])`, swatch('dark'))));
out.push(under(`[data-theme='light']`, swatch('light')).join('\n'));
out.push(under(`[data-theme='dark']`, swatch('dark')).join('\n'));

const css = readFileSync(file, 'utf8');
const from = css.indexOf(START);
const to = css.indexOf(END);
if (from < 0 || to < 0) throw new Error('app.css has no GENERATED markers');
writeFileSync(file, `${css.slice(0, from + START.length)}\n${out.join('\n')}\n${css.slice(to)}`);

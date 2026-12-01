import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import {
	ACCENTS,
	ACCENT_COLORS,
	LOOKS,
	PEOPLE,
	PERSON_COLORS,
	SIGNALS,
	SURFACES,
	THEMES,
	contrast,
	doneTint,
	type Theme
} from './look';

// ---- a small reader for app.css: enough to say what each custom property comes to ----

interface Rule {
	selector: string; // one selector of a list
	dark: boolean; // inside @media (prefers-color-scheme: dark)
	vars: Record<string, string>;
	props: Record<string, string>;
	order: number;
}

function readRules(css: string): Rule[] {
	const text = css.replace(/\/\*[\s\S]*?\*\//g, '');
	const rules: Rule[] = [];
	let order = 0;
	const walk = (chunk: string, dark: boolean) => {
		const pattern = /([^{}]+)\{([^{}]*)\}|([^{}]+)\{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}/g;
		let match: RegExpExecArray | null;
		while ((match = pattern.exec(chunk))) {
			const head = (match[1] ?? match[3]).trim();
			const body = match[2] ?? match[4];
			if (head.startsWith('@media')) {
				walk(body, head.includes('prefers-color-scheme: dark'));
				continue;
			}
			if (head.startsWith('@')) continue;
			const vars: Record<string, string> = {};
			const props: Record<string, string> = {};
			for (const declaration of body.split(';')) {
				const at = declaration.indexOf(':');
				if (at < 0) continue;
				const name = declaration.slice(0, at).trim();
				const value = declaration.slice(at + 1).trim();
				if (name.startsWith('--')) vars[name.slice(2)] = value;
				else props[name] = value;
			}
			for (const selector of head.split(',')) {
				rules.push({ selector: selector.trim().replace(/\s+/g, ' '), dark, vars, props, order: order++ });
			}
		}
	};
	walk(text, false);
	return rules;
}

const rules = readRules(readFileSync(resolve(process.cwd(), 'src/app.css'), 'utf8'));

/** How the browser would see `<html data-theme data-palette data-accent>`, or none of them. */
interface Page {
	theme?: Theme;
	palette?: string;
	accent?: string;
	deviceIsDark?: boolean;
}

function matches(selector: string, page: Page): boolean {
	const wanted = [...selector.matchAll(/\[data-(\w+)='(\w+)'\]/g)].map((m) => [m[1], m[2]]);
	const mustLack = selector.includes(':not([data-theme])');
	const pageHas: Record<string, string | undefined> = { theme: page.theme, palette: page.palette, accent: page.accent };
	if (mustLack && page.theme !== undefined) return false;
	return wanted.every(([name, value]) => !selector.includes(`:not([data-${name}])`) && pageHas[name] === value);
}

/** The custom properties on `<html>`: the matching rule with the most attribute tests wins, the later on a tie. */
function computed(page: Page): Record<string, string> {
	const hits = rules
		.filter((r) => !r.selector.includes(' .') && (!r.dark || page.deviceIsDark))
		.filter((r) => /^(:root|\[data-)/.test(r.selector) && matches(r.selector, page))
		.map((r) => ({ r, weight: (r.selector.match(/\[/g) ?? []).length + (r.selector.startsWith(':root') ? 1 : 0) }))
		.sort((a, b) => a.weight - b.weight || a.r.order - b.r.order);
	const out: Record<string, string> = {};
	for (const { r } of hits) Object.assign(out, r.vars);
	return out;
}

const expectedFor = (look: keyof typeof SURFACES, accent: (typeof ACCENTS)[number], theme: Theme) => {
	const s = SURFACES[look][theme];
	const a = ACCENT_COLORS[accent][theme];
	const f = SIGNALS[theme];
	return {
		paper: s.paper, well: s.well, card: s.card, ink: s.ink, muted: s.muted, line: s.line, edge: s.edge,
		accent: a.accent, 'accent-ink': a.accentInk, 'done-mix': `${a.doneMix}%`,
		soon: f.soon, 'soon-bg': f.soonBg, danger: f.danger, 'danger-bg': f.dangerBg, focus: f.focus
	};
};

describe('app.css says what look.ts says', () => {
	for (const theme of THEMES) {
		for (const look of LOOKS) {
			for (const accent of ACCENTS) {
				it(`${look}, ${accent}, ${theme}`, () => {
					const got = computed({ theme, palette: look, accent });
					expect(got).toMatchObject(expectedFor(look, accent, theme));
				});
			}
		}
	}

	it('is paper and green, following the device, when nothing is chosen', () => {
		expect(computed({ deviceIsDark: false })).toMatchObject(expectedFor('paper', 'green', 'light'));
		expect(computed({ deviceIsDark: true })).toMatchObject(expectedFor('paper', 'green', 'dark'));
	});

	it('draws each person colour and accent dot the same whichever look is chosen', () => {
		const find = (theme: Theme | 'default', dark: boolean, cls: string) =>
			rules.find(
				(r) =>
					r.selector.endsWith(` ${cls}`) &&
					r.dark === dark &&
					r.selector.startsWith(theme === 'default' ? ':root:not([data-theme])' : `[data-theme='${theme}']`)
			);
		for (const [where, theme, dark] of [
			['default', 'light', false],
			['default', 'dark', true],
			['light', 'light', false],
			['dark', 'dark', false]
		] as const) {
			for (const color of PERSON_COLORS) {
				const rule = find(where, dark, `.pc-${color}`);
				expect(rule?.vars, `.pc-${color} for ${where}`).toEqual({ pbg: PEOPLE[theme][color].bg, pfg: PEOPLE[theme][color].fg });
			}
			for (const accent of ACCENTS) {
				expect(find(where, dark, `.a-${accent}`)?.props.background, `.a-${accent} for ${where}`).toBe(ACCENT_COLORS[accent][theme].accent);
			}
		}
	});
});

describe('every look is readable', () => {
	for (const theme of THEMES) {
		for (const look of LOOKS) {
			for (const accent of ACCENTS) {
				it(`${look}, ${accent}, ${theme}`, () => {
					const s = SURFACES[look][theme];
					const a = ACCENT_COLORS[accent][theme];
					const f = SIGNALS[theme];
					const done = doneTint(a.accent, s.card, a.doneMix);
					const low: string[] = [];
					const text = (name: string, fg: string, bg: string) => {
						const ratio = contrast(fg, bg);
						if (ratio < 4.5) low.push(`${name} ${ratio.toFixed(2)}`);
					};
					const edge = (name: string, fg: string, bg: string) => {
						const ratio = contrast(fg, bg);
						if (ratio < 3) low.push(`${name} ${ratio.toFixed(2)} (needs 3)`);
					};
					const surfaces = { paper: s.paper, card: s.card, well: s.well, done };
					for (const [on, bg] of Object.entries(surfaces)) {
						text(`ink on ${on}`, s.ink, bg);
						text(`muted on ${on}`, s.muted, bg);
						text(`accent on ${on}`, a.accent, bg);
					}
					text('accent-ink on accent', a.accentInk, a.accent);
					text('soon on its background', f.soon, f.soonBg);
					text('danger on its background', f.danger, f.dangerBg);
					text('danger on card', f.danger, s.card);
					for (const on of ['paper', 'card', 'well'] as const) edge(`edge on ${on}`, s.edge, surfaces[on]);
					for (const on of ['paper', 'card', 'well'] as const) edge(`focus on ${on}`, f.focus, surfaces[on]);
					expect(low).toEqual([]);
				});
			}
		}
	}

	for (const theme of THEMES) {
		it(`each person colour keeps its initial readable, ${theme}`, () => {
			const low = PERSON_COLORS.filter((c) => contrast(PEOPLE[theme][c].fg, PEOPLE[theme][c].bg) < 4.5);
			expect(low).toEqual([]);
		});
	}

	it('measures contrast as the standard does', () => {
		expect(contrast('#000000', '#ffffff')).toBeCloseTo(21, 5);
		expect(contrast('#777777', '#777777')).toBeCloseTo(1, 5);
	});

	it('mixes the done tint as color-mix does', () => {
		expect(doneTint('#000000', '#ffffff', 10)).toBe('#e6e6e6');
	});
});

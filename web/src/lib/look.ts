/**
 * erelong's look (ADR-024), in one place. `app.css` carries the same values as CSS; a test reads
 * that file and fails if the two differ, and checks every combination for contrast. To add a
 * look, accent or person colour: add it here, regenerate the CSS block, and the test does the rest.
 */
export const LOOKS = ['paper', 'stone', 'plain'] as const;
export const ACCENTS = ['green', 'blue', 'plum', 'graphite'] as const;
export const MODES = ['light', 'dark', 'auto'] as const;
export const THEMES = ['light', 'dark'] as const;
export const PERSON_COLORS = ['teal', 'blue', 'plum', 'clay', 'gold', 'olive', 'rose', 'stone'] as const;

export type Look = (typeof LOOKS)[number];
export type Accent = (typeof ACCENTS)[number];
export type Mode = (typeof MODES)[number];
export type Theme = (typeof THEMES)[number];
export type PersonColor = (typeof PERSON_COLORS)[number];

export interface Appearance {
	look: Look;
	accent: Accent;
	mode: Mode;
}

/** What a person has before they choose: warm paper, green, and whatever the device is set to. */
export const DEFAULT_APPEARANCE: Appearance = { look: 'paper', accent: 'green', mode: 'auto' };

/** Plain words for the choosers on the account page. */
export const LOOK_NAMES: Record<Look, string> = { paper: 'Paper', stone: 'Stone', plain: 'Plain' };
export const ACCENT_NAMES: Record<Accent, string> = {
	green: 'Green',
	blue: 'Blue',
	plum: 'Plum',
	graphite: 'Graphite'
};
export const MODE_NAMES: Record<Mode, string> = { light: 'Light', dark: 'Dark', auto: 'Auto' };
export const COLOR_NAMES: Record<PersonColor, string> = {
	teal: 'Teal',
	blue: 'Blue',
	plum: 'Plum',
	clay: 'Clay',
	gold: 'Gold',
	olive: 'Olive',
	rose: 'Rose',
	stone: 'Stone'
};

export function isLook(value: unknown): value is Look {
	return LOOKS.includes(value as Look);
}
export function isAccent(value: unknown): value is Accent {
	return ACCENTS.includes(value as Accent);
}
export function isMode(value: unknown): value is Mode {
	return MODES.includes(value as Mode);
}
export function isPersonColor(value: unknown): value is PersonColor {
	return PERSON_COLORS.includes(value as PersonColor);
}

/** The surfaces of a look: what the page, a column and a card sit on, and the ink and edges on them. */
export interface Surfaces {
	paper: string;
	well: string;
	card: string;
	ink: string;
	muted: string;
	line: string;
	edge: string;
}

export const SURFACES: Record<Look, Record<Theme, Surfaces>> = {
	paper: {
		light: { paper: '#f4efe6', well: '#ebe4d6', card: '#fffdf8', ink: '#2b2a27', muted: '#5f5a52', line: '#cfc6b5', edge: '#857d6e' },
		dark: { paper: '#1b1a18', well: '#211f1c', card: '#2a2723', ink: '#ece6d8', muted: '#aaa395', line: '#4a463b', edge: '#847e70' }
	},
	stone: {
		light: { paper: '#eef0f2', well: '#e1e5e9', card: '#fbfcfd', ink: '#23272b', muted: '#565d65', line: '#c8cdd3', edge: '#7b838c' },
		dark: { paper: '#17191b', well: '#1d2023', card: '#24282c', ink: '#e6e9ec', muted: '#a2a9b1', line: '#3d434a', edge: '#7d858e' }
	},
	plain: {
		light: { paper: '#ffffff', well: '#f0f0f0', card: '#ffffff', ink: '#111111', muted: '#545454', line: '#cfcfcf', edge: '#767676' },
		dark: { paper: '#121212', well: '#1b1b1b', card: '#242424', ink: '#f2f2f2', muted: '#b0b0b0', line: '#3f3f3f', edge: '#7a7a7a' }
	}
};

export interface AccentColors {
	accent: string;
	accentInk: string;
	/** How much of the accent tints a finished card, in percent. */
	doneMix: number;
}

export const ACCENT_COLORS: Record<Accent, Record<Theme, AccentColors>> = {
	green: {
		light: { accent: '#2f5d50', accentInk: '#ffffff', doneMix: 12 },
		dark: { accent: '#6fae9a', accentInk: '#12211c', doneMix: 12 }
	},
	blue: {
		light: { accent: '#2b5a8a', accentInk: '#ffffff', doneMix: 12 },
		dark: { accent: '#86b4e0', accentInk: '#10202f', doneMix: 12 }
	},
	plum: {
		light: { accent: '#7a3b6b', accentInk: '#ffffff', doneMix: 12 },
		dark: { accent: '#d49cc6', accentInk: '#2b1426', doneMix: 12 }
	},
	graphite: {
		light: { accent: '#3d3d3d', accentInk: '#ffffff', doneMix: 10 },
		dark: { accent: '#d0d0d0', accentInk: '#161616', doneMix: 10 }
	}
};

/** The same in every look and accent: "soon" in amber, "late" and "danger" in brick red, the focus ring. */
export interface Signals {
	soon: string;
	soonBg: string;
	danger: string;
	dangerBg: string;
	focus: string;
}

export const SIGNALS: Record<Theme, Signals> = {
	light: { soon: '#7a4d0c', soonBg: '#f6e6c6', danger: '#9a3b2e', dangerBg: '#f6dcd5', focus: '#b4691f' },
	dark: { soon: '#e6b36a', soonBg: '#3a2e17', danger: '#e8998a', dangerBg: '#40231e', focus: '#e0a15a' }
};

/** The eight person colours: a soft fill and the ink on it. */
export const PEOPLE: Record<Theme, Record<PersonColor, { bg: string; fg: string }>> = {
	light: {
		teal: { bg: '#cfe6e0', fg: '#1f4a40' },
		blue: { bg: '#d3e2f3', fg: '#1f4268' },
		plum: { bg: '#e8d5e4', fg: '#5c2a50' },
		clay: { bg: '#f1dccf', fg: '#6e3318' },
		gold: { bg: '#efe3bd', fg: '#5e4508' },
		olive: { bg: '#dfe6c6', fg: '#3f4a14' },
		rose: { bg: '#f3d3d8', fg: '#722a38' },
		stone: { bg: '#dcdcd6', fg: '#3a3a36' }
	},
	dark: {
		teal: { bg: '#214a41', fg: '#bfe6dc' },
		blue: { bg: '#223d5e', fg: '#c7ddf5' },
		plum: { bg: '#4a2b43', fg: '#efcde8' },
		clay: { bg: '#5a3320', fg: '#f5d3bf' },
		gold: { bg: '#4d3d12', fg: '#f2e2a8' },
		olive: { bg: '#3a4318', fg: '#dbe5b0' },
		rose: { bg: '#5a2a33', fg: '#f6c9d1' },
		stone: { bg: '#3b3b37', fg: '#dedcd4' }
	}
};

/** The finished-card tint: the accent mixed over the card, as CSS `color-mix` does it (sRGB). */
export function doneTint(accent: string, card: string, mixPercent: number): string {
	const a = hexToRgb(accent);
	const c = hexToRgb(card);
	const p = mixPercent / 100;
	return rgbToHex(a.map((x, i) => x * p + c[i] * (1 - p)));
}

function hexToRgb(hex: string): number[] {
	const h = hex.replace('#', '');
	return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
}

function rgbToHex(rgb: number[]): string {
	return '#' + rgb.map((x) => Math.round(x).toString(16).padStart(2, '0')).join('');
}

function luminance(hex: string): number {
	const [r, g, b] = hexToRgb(hex).map((c) => {
		const s = c / 255;
		return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
	});
	return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio of two `#rrggbb` colours, from 1 to 21. */
export function contrast(a: string, b: string): number {
	const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
	return (hi + 0.05) / (lo + 0.05);
}

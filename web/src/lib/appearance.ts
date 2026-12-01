/**
 * Putting a person's look on the page (ADR-024). `<html>` carries `data-theme` (light or dark),
 * `data-palette` (the look) and `data-accent`; `app.css` does the rest. Without the `appearance`
 * switch, or signed out, the look is the default, except light, dark or auto, which the device
 * also remembers so the sign-in page honours it.
 */
import { DEFAULT_APPEARANCE, isMode, type Appearance, type Mode, type Theme } from '#lib/look.ts';

/** Where the device keeps the light/dark/auto choice. `static/theme-init.js` reads the same key. */
export const MODE_KEY = 'erelong.mode';

const DARK_QUERY = '(prefers-color-scheme: dark)';

/** Light or dark for a choice; `auto` follows the device. */
export function resolveTheme(mode: Mode, deviceIsDark: boolean): Theme {
	if (mode === 'auto') return deviceIsDark ? 'dark' : 'light';
	return mode;
}

/** The choice kept on this device; `auto` when there is none, or it cannot be read. */
export function storedMode(storage: Pick<Storage, 'getItem'> | null = browserStorage()): Mode {
	try {
		const value = storage?.getItem(MODE_KEY);
		return isMode(value) ? value : 'auto';
	} catch {
		return 'auto';
	}
}

export function rememberMode(mode: Mode, storage: Pick<Storage, 'setItem'> | null = browserStorage()): void {
	try {
		storage?.setItem(MODE_KEY, mode);
	} catch {
		// private windows and blocked storage: the look still works, it is just not kept here
	}
}

/** What to show: their own choice when the switch is on and they are signed in, else the defaults. */
export function chooseAppearance(on: boolean, mine: Appearance | null | undefined, stored: Mode): Appearance {
	if (on && mine) return mine;
	return { ...DEFAULT_APPEARANCE, mode: stored };
}

export function applyLook(root: HTMLElement, appearance: Appearance, deviceIsDark: boolean): void {
	root.dataset.theme = resolveTheme(appearance.mode, deviceIsDark);
	root.dataset.palette = appearance.look;
	root.dataset.accent = appearance.accent;
}

/**
 * Puts the look on the page now and, when it is `auto`, again each time the device switches
 * between light and dark. Returns a function that stops following.
 */
export function showLook(appearance: Appearance, root: HTMLElement = document.documentElement): () => void {
	const query = typeof matchMedia === 'function' ? matchMedia(DARK_QUERY) : null;
	const paint = () => applyLook(root, appearance, query?.matches ?? false);
	paint();
	if (appearance.mode !== 'auto' || !query) return () => {};
	query.addEventListener('change', paint);
	return () => query.removeEventListener('change', paint);
}

function browserStorage(): Storage | null {
	try {
		return typeof localStorage === 'undefined' ? null : localStorage;
	} catch {
		return null; // some browsers throw just for looking at it
	}
}

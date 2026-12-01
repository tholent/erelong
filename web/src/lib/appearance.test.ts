import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { applyLook, chooseAppearance, MODE_KEY, rememberMode, resolveTheme, showLook, storedMode } from './appearance';
import { DEFAULT_APPEARANCE } from './look';

const store = (value: string | null) => ({ getItem: () => value });

afterEach(() => {
	vi.unstubAllGlobals();
	for (const name of ['theme', 'palette', 'accent']) delete document.documentElement.dataset[name];
});

describe('light, dark or auto', () => {
	it('uses what was chosen, and follows the device for auto', () => {
		expect(resolveTheme('light', true)).toBe('light');
		expect(resolveTheme('dark', false)).toBe('dark');
		expect(resolveTheme('auto', true)).toBe('dark');
		expect(resolveTheme('auto', false)).toBe('light');
	});

	it('reads the choice kept on the device, and says auto when there is none or it is nonsense', () => {
		expect(storedMode(store('dark'))).toBe('dark');
		expect(storedMode(store(null))).toBe('auto');
		expect(storedMode(store('purple'))).toBe('auto');
		expect(storedMode(null)).toBe('auto');
	});

	it('does not fall over when the device will not let it read or write', () => {
		const refuses = {
			getItem: () => {
				throw new Error('blocked');
			},
			setItem: () => {
				throw new Error('blocked');
			}
		};
		expect(storedMode(refuses)).toBe('auto');
		expect(() => rememberMode('dark', refuses)).not.toThrow();
	});

	it('keeps the choice under the key the start-up script reads', () => {
		const kept: Record<string, string> = {};
		rememberMode('dark', { setItem: (k, v) => void (kept[k] = v) });
		expect(kept).toEqual({ [MODE_KEY]: 'dark' });
	});
});

describe('which look to show', () => {
	const mine = { look: 'stone', accent: 'plum', mode: 'dark' } as const;

	it('is their own when the switch is on and they are signed in', () => {
		expect(chooseAppearance(true, mine, 'light')).toEqual(mine);
	});

	it('is the default, with the device’s light or dark, when the switch is off or nobody is signed in', () => {
		expect(chooseAppearance(false, mine, 'dark')).toEqual({ ...DEFAULT_APPEARANCE, mode: 'dark' });
		expect(chooseAppearance(true, null, 'light')).toEqual({ ...DEFAULT_APPEARANCE, mode: 'light' });
		expect(chooseAppearance(true, undefined, 'auto')).toEqual(DEFAULT_APPEARANCE);
	});
});

describe('putting it on the page', () => {
	it('sets the three attributes on the page', () => {
		applyLook(document.documentElement, { look: 'plain', accent: 'blue', mode: 'dark' }, false);
		expect(document.documentElement.dataset).toMatchObject({ theme: 'dark', palette: 'plain', accent: 'blue' });
	});

	it('follows the device for auto, and stops when told to', () => {
		let dark = false;
		let onChange = () => {};
		vi.stubGlobal('matchMedia', () => ({
			get matches() {
				return dark;
			},
			addEventListener: (_: string, fn: () => void) => (onChange = fn),
			removeEventListener: () => (onChange = () => {})
		}));
		const stop = showLook({ look: 'paper', accent: 'green', mode: 'auto' });
		expect(document.documentElement.dataset.theme).toBe('light');
		dark = true;
		onChange();
		expect(document.documentElement.dataset.theme).toBe('dark');
		stop();
		dark = false;
		onChange();
		expect(document.documentElement.dataset.theme).toBe('dark');
	});

	it('ignores the device when light or dark was chosen', () => {
		vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
		showLook({ look: 'paper', accent: 'green', mode: 'light' });
		expect(document.documentElement.dataset.theme).toBe('light');
	});
});

describe('the start-up script that stops a flash of the wrong theme', () => {
	const script = readFileSync(resolve(process.cwd(), 'static/theme-init.js'), 'utf8');
	const run = (stored: string | null, deviceIsDark: boolean) => {
		vi.stubGlobal('localStorage', { getItem: (key: string) => (key === MODE_KEY ? stored : null) });
		vi.stubGlobal('matchMedia', () => ({ matches: deviceIsDark }));
		new Function(script)();
		return document.documentElement.dataset.theme;
	};

	it('reads the same key as the app and honours dark and light', () => {
		expect(run('dark', false)).toBe('dark');
		expect(run('light', true)).toBe('light');
	});

	it('follows the device for auto, or when nothing is kept', () => {
		expect(run('auto', true)).toBe('dark');
		expect(run(null, false)).toBe('light');
	});

	it('leaves the page alone when the device will not say', () => {
		vi.stubGlobal('localStorage', {
			getItem: () => {
				throw new Error('blocked');
			}
		});
		new Function(script)();
		expect(document.documentElement.dataset.theme).toBeUndefined();
	});

	it('is loaded by app.html as a file of its own, which the page’s content-security policy allows', () => {
		const html = readFileSync(resolve(process.cwd(), 'src/app.html'), 'utf8');
		expect(html).toContain('<script src="/theme-init.js"></script>');
		expect(html).not.toMatch(/<script>/);
	});
});

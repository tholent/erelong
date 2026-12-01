import { existsSync, readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

// vitest runs from the web folder
const STATIC = resolve(process.cwd(), 'static');
const manifest = JSON.parse(readFileSync(resolve(STATIC, 'manifest.webmanifest'), 'utf8'));

// width and height of a PNG, read from its header
function size(path: string): [number, number] {
	const bytes = readFileSync(path);
	return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)];
}

describe('the web app manifest', () => {
	it('names the app and opens it full screen from the front page', () => {
		expect(manifest).toMatchObject({
			name: 'erelong',
			short_name: 'erelong',
			start_url: '/',
			scope: '/',
			display: 'standalone'
		});
		expect(manifest.description).toBeTruthy();
	});

	it('takes its colours from the Paper look', () => {
		expect(manifest.theme_color).toBe('#2f5d50');
		expect(manifest.background_color).toBe('#f4efe6');
		expect(readFileSync(resolve(process.cwd(), 'src/app.html'), 'utf8')).toContain(`content="${manifest.theme_color}"`);
	});

	it('has every icon it names, at the size it says', () => {
		expect(manifest.icons.length).toBeGreaterThanOrEqual(3);
		for (const icon of manifest.icons) {
			const file = resolve(STATIC, icon.src.replace(/^\//, ''));
			expect(existsSync(file), icon.src).toBe(true);
			const [w, h] = icon.sizes.split('x').map(Number);
			expect(size(file), icon.src).toEqual([w, h]);
			expect(icon.type).toBe('image/png');
		}
		const has = (purpose: string, side: number) =>
			manifest.icons.some((i: { purpose: string; sizes: string }) => i.purpose === purpose && i.sizes === `${side}x${side}`);
		expect(has('any', 192)).toBe(true);
		expect(has('any', 512)).toBe(true);
		expect(has('maskable', 512)).toBe(true);
	});

	it('has the home-screen icon iPhones use', () => {
		const file = resolve(STATIC, 'icons/apple-touch-icon.png');
		expect(statSync(file).size).toBeGreaterThan(0);
		expect(size(file)).toEqual([180, 180]);
	});
});

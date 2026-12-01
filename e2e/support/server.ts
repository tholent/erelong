import { execFile } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:net';
import { mkdtemp } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { promisify } from 'node:util';

const run = promisify(execFile);
const script = resolve(import.meta.dirname, '../server.sh');

/** One throwaway erelong server with no household yet, and the one-time code that sets one up. */
export type Server = { baseUrl: string; setupCode: string; dir: string };

/** The first free port from E2E_PORT_START (when set) upward, otherwise any free port. */
async function freePort(): Promise<number> {
	const start = Number(process.env.E2E_PORT_START ?? 0);
	for (let port = start; port === 0 || port < start + 20; port++) {
		const free = await new Promise<number | null>((done) => {
			const probe = createServer();
			probe.once('error', () => done(null));
			probe.listen(port, '127.0.0.1', () => {
				const address = probe.address();
				probe.close(() => done(typeof address === 'object' && address ? address.port : null));
			});
		});
		if (free) return free;
	}
	throw new Error(`no free port from ${start}`);
}

export async function startServer(): Promise<Server> {
	const mode = process.env.E2E_MODE ?? 'local';
	const root = process.env.E2E_RUN_DIR ?? (await mkdtemp(join(tmpdir(), 'erelong-e2e-')));
	const dir = await mkdtemp(join(root, 'run-'));
	const args = ['start', mode, dir, String(await freePort())];
	if (mode === 'image') args.push(process.env.E2E_IMAGE ?? 'erelong:ci');
	await run(script, args);
	const env = Object.fromEntries(
		(await readFile(join(dir, 'env'), 'utf8')).trim().split('\n').map((line) => line.split('=') as [string, string])
	);
	return { baseUrl: env.E2E_BASE_URL, setupCode: env.E2E_SETUP_CODE, dir };
}

export async function stopServer(server: Server): Promise<void> {
	await run(script, ['stop', server.dir]);
}

export const serverLog = (server: Server) => readFile(join(server.dir, 'server.log'), 'utf8').catch(() => '');

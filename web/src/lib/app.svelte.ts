import { api, ApiError, type Me } from '#lib/api.ts';
import type { Features } from '#lib/features.ts';
import { LiveChannel } from '#lib/live.ts';

export type Phase = 'loading' | 'needs-setup' | 'signed-out' | 'signed-in' | 'unreachable';

/** What the whole app knows: who is signed in, which switches are on, and the live channel. */
class AppState {
	phase = $state<Phase>('loading');
	me = $state<Me | null>(null);
	features = $state<Features>({});
	live = $state<'connecting' | 'open' | 'closed'>('closed');
	channel: LiveChannel | null = null;

	async load(): Promise<void> {
		try {
			const [status, features] = await Promise.all([api.setupStatus(), api.features()]);
			this.features = features.features;
			if (status.needs_setup) {
				this.me = null;
				this.phase = 'needs-setup';
				return;
			}
			try {
				this.signIn(await api.me());
			} catch (error) {
				if (!(error instanceof ApiError) || error.status !== 401) throw error;
				this.signOutLocally();
			}
		} catch {
			this.phase = 'unreachable';
		}
	}

	signIn(me: Me): void {
		this.me = me;
		this.phase = 'signed-in';
		this.openChannel();
	}

	signOutLocally(): void {
		this.channel?.stop();
		this.channel = null;
		this.me = null;
		this.phase = 'signed-out';
	}

	async signOut(): Promise<void> {
		try {
			await api.logout();
		} finally {
			this.signOutLocally();
		}
	}

	private openChannel(): void {
		if (this.channel) return;
		this.channel = new LiveChannel((state) => {
			this.live = state;
			// A closed stream usually means the login ended: look, and fall back to the login page.
			if (state === 'closed' && this.phase === 'signed-in') void this.recheck();
		});
		this.channel.start();
	}

	private async recheck(): Promise<void> {
		try {
			await api.me();
		} catch (error) {
			if (error instanceof ApiError && error.status === 401) this.signOutLocally();
		}
	}
}

export const app = new AppState();

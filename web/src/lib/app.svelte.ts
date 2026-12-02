import { api, ApiError, type Me } from '#lib/api.ts';
import { chooseAppearance, rememberMode as keepMode, storedMode } from '#lib/appearance.ts';
import { isOn, type Features } from '#lib/features.ts';
import type { Appearance, PersonColor } from '#lib/look.ts';
import { LiveChannel } from '#lib/live.ts';
import * as offline from '#lib/offline/index.ts';

// Signing out with no signal cannot end the login on the server. The phone remembers that it owes
// that, and does it first thing when a signal returns, so the next person is not signed in as the last.
const OWED = 'erelong.signout-owed';
const oweSignOut = (): void => {
	try {
		localStorage.setItem(OWED, '1');
	} catch {
		// no storage, nothing to remember
	}
};
const isSignOutOwed = (): boolean => {
	try {
		return localStorage.getItem(OWED) === '1';
	} catch {
		return false;
	}
};
const clearOwedSignOut = (): void => {
	try {
		localStorage.removeItem(OWED);
	} catch {
		// nothing was kept
	}
};

export type Phase = 'loading' | 'needs-setup' | 'signed-out' | 'signed-in' | 'unreachable';

/** What the whole app knows: who is signed in, which switches are on, and the live channel. */
class AppState {
	phase = $state<Phase>('loading');
	me = $state<Me | null>(null);
	features = $state<Features>({});
	live = $state<'connecting' | 'open' | 'closed'>('closed');
	channel: LiveChannel | null = null;
	/** With the `offline` switch on: whether the server can be reached, ticks waiting to be sent, and ticks it refused. */
	signal = $state<'ok' | 'none'>('ok');
	waiting = $state(0);
	unsent = $state(0);
	/** True when the app started from what the phone kept, with no signal; the first live answer sets it right. */
	fromSaved = false;

	/** The look to show now: your own when the switch is on and you are signed in, else the default. */
	get look(): Appearance {
		return chooseAppearance(isOn(this.features, 'appearance'), this.me?.appearance, storedMode());
	}

	/** Chooses your look. The page changes at once; if the server says no, it changes back and this throws. */
	async chooseLook(next: Appearance): Promise<void> {
		const me = this.me;
		if (!me) return;
		const before = me.appearance;
		me.appearance = next;
		try {
			me.appearance = await api.setAppearance(next);
		} catch (error) {
			me.appearance = before;
			throw error;
		}
	}

	/** Chooses the colour beside your initial; the same rules as `chooseLook`. */
	async chooseColor(color: PersonColor): Promise<void> {
		const me = this.me;
		if (!me) return;
		const before = me.member.color;
		me.member.color = color;
		try {
			me.member = await api.setColor(color);
		} catch (error) {
			me.member.color = before;
			throw error;
		}
	}

	/** Keeps the light/dark/auto choice on this device, so the sign-in page honours it. */
	rememberMode(): void {
		if (this.me && isOn(this.features, 'appearance')) keepMode(this.me.appearance.mode);
	}

	async load(): Promise<void> {
		try {
			const [status, features] = await Promise.all([api.setupStatus(), api.features()]);
			this.features = features.features;
			this.fromSaved = false;
			// Nothing is kept on the phone unless the switch is on; an old store goes.
			if (!isOn(this.features, 'offline')) void offline.removeDatabase();
			if (status.needs_setup) {
				this.me = null;
				this.phase = 'needs-setup';
				return;
			}
			try {
				await this.finishOwedSignOut();
				this.signIn(await api.me());
			} catch (error) {
				if (!(error instanceof ApiError) || error.status !== 401) throw error;
				this.signOutLocally(true);
			}
		} catch (error) {
			if (offline.isNoSignal(error) && (await this.startFromSaved())) return;
			this.phase = 'unreachable';
		}
	}

	/** With no signal: start as the last signed-in member, from what the phone kept. False when it kept nothing. */
	private async startFromSaved(): Promise<boolean> {
		const saved = await offline.savedSession();
		if (!saved || !isOn(saved.features, 'offline')) return false;
		// A copy older than a login lasts is not trusted to start the app: the person may have been removed meanwhile.
		if (Date.now() - saved.savedAt > offline.SAVED_COPY_DAYS * 24 * 3600 * 1000) {
			await offline.forgetCopies();
			return false;
		}
		this.features = saved.features;
		this.fromSaved = true;
		this.signal = 'none';
		this.me = saved.me;
		this.phase = 'signed-in';
		this.openChannel();
		this.keepOffline();
		return true;
	}

	signIn(me: Me): void {
		clearOwedSignOut();
		this.me = me;
		this.phase = 'signed-in';
		this.openChannel();
		if (isOn(this.features, 'offline')) {
			void offline.remember(me, $state.snapshot(this.features));
			this.keepOffline();
		}
	}

	/** Starts sending ticks that wait, now and when the signal returns. */
	private keepOffline(): void {
		offline.startSync();
	}

	/**
	 * Forgets who is signed in. `loginEnded` is for the server ending the login: what the phone
	 * kept of the household goes, but ticks still waiting stay for the same member. Signing out
	 * on purpose deletes everything.
	 */
	signOutLocally(loginEnded = false): void {
		this.channel?.stop();
		this.channel = null;
		this.me = null;
		this.phase = 'signed-out';
		offline.stopSync();
		void (loginEnded ? offline.forgetCopies() : offline.clearAll());
	}

	/** Removes everything kept on this phone: copies and waiting ticks. The phone stays this member's. */
	async clearOfflineData(): Promise<void> {
		await offline.clearAll();
		if (this.me) await offline.adopt(this.me.member.id);
	}

	async signOut(): Promise<void> {
		try {
			await api.logout();
		} catch {
			// The server did not hear, so the login is still alive: end it as soon as there is a signal.
			oweSignOut();
		} finally {
			this.signOutLocally();
		}
	}

	/** A sign-out made with no signal ends the login on the server now, before anyone is signed in again. */
	private async finishOwedSignOut(): Promise<void> {
		if (!isSignOutOwed()) return;
		try {
			await api.logout();
		} catch (error) {
			// No answer yet: stay owed. An answer of any kind (the login was already gone) settles it.
			if (offline.isNoSignal(error)) throw error;
		}
		clearOwedSignOut();
	}

	private openChannel(): void {
		if (this.channel) return;
		this.channel = new LiveChannel((state) => {
			this.live = state;
			if (state === 'open') this.reconnected();
			// A closed stream usually means the login ended: look, and fall back to the login page.
			if (state === 'closed' && this.phase === 'signed-in') void this.recheck();
		});
		this.channel.start();
	}

	/** The live channel is open: there is a signal. Settle what the phone held, and send ticks that wait. */
	private reconnected(): void {
		if (!isOn(this.features, 'offline')) return;
		this.signal = 'ok';
		if (this.fromSaved) void this.load();
		void offline.drain();
	}

	private async recheck(): Promise<void> {
		try {
			await api.me();
		} catch (error) {
			if (error instanceof ApiError && error.status === 401) this.signOutLocally(true);
		}
	}
}

export const app = new AppState();

// The offline layer asks the app whether its switch is on, and tells the app what it learns.
offline.configure(() => isOn(app.features, 'offline'));
offline.onStatus((now) => {
	app.signal = now.signal;
	app.waiting = now.waiting;
	app.unsent = now.unsent;
});
offline.onSignedOut(() => app.signOutLocally(true));

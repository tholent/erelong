import {
	api,
	ApiError,
	describe,
	type BoardDetail,
	type BoardView,
	type Card,
	type CardType,
	type Column,
	type Member
} from '#lib/api.ts';
import { read } from '#lib/offline/index.ts';
import { finishedLine, inColumn, moveLocally } from './helpers.ts';

/** How many finished cards the board asks for; the full list is a page of its own (`/boards/<id>/done`). */
const DONE_SHOWN = 100;

export type BoardPhase = 'loading' | 'ready' | 'missing' | 'error';

/**
 * What one board screen knows. Every change shows at once (worked out here), is sent to the
 * server, and the board is asked for again afterwards, so what stays on screen is what the
 * server says. An event never carries words: it only makes the screen ask again (`load`).
 */
export class BoardModel {
	phase = $state<BoardPhase>('loading');
	board = $state<BoardDetail | null>(null);
	members = $state<Member[]>([]);
	open = $state<Card[]>([]);
	done = $state<Card[]>([]);
	/** True when more finished cards exist than are shown. */
	moreDone = $state(false);
	/** The plain line said after finishing a card. */
	payoff = $state('');
	/** The card that has just been finished, for the settling movement. */
	fresh = $state<string | null>(null);
	/** A problem with the last change, in plain words. */
	problem = $state('');
	/** Show the cards you hid for yourself too (the `views` switch). */
	showHidden = $state(false);
	private turn = 0;

	constructor(
		readonly id: string,
		/** Without the `cards` switch the board shows its columns and no cards. */
		private withCards: boolean
	) {}

	get columns(): Column[] {
		return this.board?.columns ?? [];
	}

	get doneColumn(): Column | undefined {
		return this.columns.find((column) => column.is_done);
	}

	cardsIn(column: Column): Card[] {
		return inColumn({ open: this.open, done: this.done }, column);
	}

	person(id: string): { name: string; color?: Member['color']; picture?: string | null } {
		const member = this.members.find((one) => one.id === id);
		if (member) return { name: member.name, color: member.color, picture: member.picture };
		return { name: this.board?.sees.find((one) => one.id === id)?.name ?? 'Someone' };
	}

	async load(): Promise<void> {
		const turn = ++this.turn;
		const hidden = this.showHidden;
		try {
			const [board, members, open, finished] = await Promise.all([
				read(`board:${this.id}`, () => api.board(this.id)),
				read('members', () => api.members()),
				this.withCards
					? read(`board:${this.id}:cards${hidden ? ':all' : ''}`, () => api.cards(this.id, hidden))
					: Promise.resolve([] as Card[]),
				this.withCards
					? read(`board:${this.id}:done${hidden ? ':all' : ''}`, () =>
							api.doneList(this.id, { limit: DONE_SHOWN, includeHidden: hidden })
						)
					: Promise.resolve({ cards: [] as Card[], next_cursor: null })
			]);
			if (turn !== this.turn) return; // a newer answer is on its way, or already here
			this.board = board;
			this.members = members;
			this.open = open;
			this.done = finished.cards;
			this.moreDone = finished.next_cursor !== null;
			this.phase = 'ready';
		} catch (error) {
			if (turn !== this.turn) return;
			if (error instanceof ApiError && error.status === 404) this.phase = 'missing';
			else if (this.phase !== 'ready') {
				this.phase = 'error';
				this.problem = describe(error);
			} else this.problem = describe(error);
		}
	}

	/** Press the circle: finish the card, or open it again. */
	finish(card: Card): Promise<void> {
		const finishing = card.status !== 'done';
		const target = finishing ? this.doneColumn : this.columns.find((column) => !column.is_done);
		return this.change(card, target, undefined, () => api.setDone(card.id, finishing));
	}

	/** Move a card to a column, at a place in it (left out, the bottom). */
	move(card: Card, column: Column, index?: number): Promise<void> {
		return this.change(card, column, index, () => api.moveCard(card.id, column.id, index));
	}

	private async change(
		card: Card,
		column: Column | undefined,
		index: number | undefined,
		send: () => Promise<unknown>
	): Promise<void> {
		this.problem = '';
		const before = { open: this.open, done: this.done };
		const reopened = card.status === 'done' && !column?.is_done;
		if (column) {
			const after = moveLocally(before, card.id, column, index);
			this.open = after.open;
			this.done = after.done;
		}
		this.say(card, column, reopened);
		try {
			await send();
		} catch (error) {
			this.open = before.open;
			this.done = before.done;
			this.payoff = '';
			this.fresh = null;
			this.problem = describe(error);
		}
		await this.load();
	}

	private say(card: Card, column: Column | undefined, reopened: boolean): void {
		if (column?.is_done && card.status !== 'done') {
			this.fresh = card.id;
			this.payoff = finishedLine(this.done.length, this.open.length + this.done.length, this.moreDone);
		} else if (reopened) {
			this.fresh = null;
			this.payoff = `“${card.title}” is open again.`;
		} else {
			this.fresh = null;
			this.payoff = column && column.id !== card.column_id ? `“${card.title}” moved to ${column.name}.` : '';
		}
	}

	/** A new card at the bottom of a column (left out, the first open one); throws if the server says no. */
	async addCard(column: Column | undefined, title: string, type?: CardType): Promise<void> {
		await api.addCard(this.id, { title, column_id: column?.id, type });
		await this.load();
	}

	async addColumn(name: string): Promise<void> {
		await api.addColumn(this.id, name);
		await this.load();
	}

	async renameColumn(column: Column, name: string): Promise<void> {
		await api.changeColumn(this.id, column.id, { name });
		await this.load();
	}

	/** `null` goes back to the view the board's kind gives; `say` also puts a plain line on screen. */
	async chooseView(view: BoardView | null, say = false): Promise<void> {
		this.problem = '';
		try {
			const changed = await api.chooseView(this.id, view);
			if (this.board) this.board = { ...this.board, view: changed.view };
			if (say) {
				this.payoff =
					view === null
						? 'Back to the board’s own view. Only you see it this way.'
						: 'Only you see the board this way, on every device.';
			}
		} catch (error) {
			this.problem = describe(error);
		}
	}

	/** Show or leave out the cards you hid for yourself, and look again. */
	async setShowHidden(on: boolean): Promise<void> {
		this.showHidden = on;
		await this.load();
	}
}

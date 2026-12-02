/** The web app talks to the server only through the public API (P8). */
import type { Accent, Appearance, Look, Mode, PersonColor } from '#lib/look.ts';

export type Role = 'adult' | 'member';

export interface Member {
	id: string;
	name: string;
	role: Role;
	tz: string;
	/** The colour beside their initial; the whole household sees it. */
	color: PersonColor;
	/** True until the person has used their join code and chosen a password. */
	pending: boolean;
	/** Where their picture is, with a stamp that changes when they change it. Null (or left out) means the initial shows; always null while the `pictures` switch is off. */
	picture?: string | null;
}

export interface Household {
	id: string;
	name: string;
}

export interface Me {
	member: Member;
	household: Household;
	/** Your own look: only you see it. */
	appearance: Appearance;
}

export type { Accent, Appearance, Look, Mode, PersonColor };

/** A household is `household`; a board only its owner and chosen people see is `shared`. */
export type BoardKind = 'kanban' | 'lists';
export type Visibility = 'household' | 'private' | 'shared';
export type BoardView = 'cards' | 'checklist';

export interface Person {
	id: string;
	name: string;
}

export interface Column {
	id: string;
	board_id: string;
	name: string;
	/** Left to right, from 0. */
	position: number;
	is_done: boolean;
}

export interface Board {
	id: string;
	name: string;
	kind: BoardKind;
	visibility: Visibility;
	owner_id: string;
	/** True when you own it: only the owner renames it or changes who sees it. */
	mine: boolean;
	/** The view you get: your own choice, else the one the board's kind gives. */
	view: BoardView;
	/** Your own "hide for me"; nobody else is told. */
	hidden: boolean;
	created_at: string;
	/** Who can see the board (owner first, then the rest by name). */
	sees: Person[];
	/** The same in a few plain words, from your point of view: "Everyone", "Only me". */
	label: string;
}

export interface BoardDetail extends Board {
	/** In order, left to right. */
	columns: Column[];
}

export interface NewBoard {
	name: string;
	kind?: BoardKind;
	visibility?: Visibility;
	/** Member ids; only for a shared board. */
	shared_with?: string[];
}

export type BoardChanges = Partial<NewBoard>;

export type CardType = 'task' | 'trip';

export interface Card {
	id: string;
	board_id: string;
	column_id: string;
	type: CardType;
	title: string;
	description: string;
	/** Within its column, from 0. */
	position: number;
	/** An ISO time in UTC, or null. */
	due_at: string | null;
	labels: string[];
	status: 'open' | 'done';
	done_at: string | null;
	assignee_ids: string[];
	/** Whether you have hidden it for yourself. */
	hidden: boolean;
	created_by: string | null;
	created_at: string;
	updated_at: string;
	items_total: number;
	items_checked: number;
}

export interface ChecklistItem {
	id: string;
	card_id: string;
	text: string;
	checked: boolean;
	checked_at: string | null;
	/** From 0. */
	position: number;
}

export interface CardDetail extends Card {
	/** In order. */
	items: ChecklistItem[];
}

export interface NewCard {
	title: string;
	description?: string;
	type?: CardType;
	/** Left out, the card goes in the first open column. */
	column_id?: string;
	/** An ISO time with its offset. */
	due_at?: string | null;
	labels?: string[];
	assignee_ids?: string[];
	/** Checklist items to start with. */
	items?: string[];
}

/** Only what is sent changes; `due_at: null` clears the date, nothing else may be null. */
export interface CardChanges {
	title?: string;
	description?: string;
	due_at?: string | null;
	labels?: string[];
	assignee_ids?: string[];
	type?: CardType;
}

export interface DonePage {
	/** Newest finished first. */
	cards: Card[];
	/** Pass it back as `cursor` for the next page; null on the last. */
	next_cursor: string | null;
}

/** One row of Today: a card assigned to you, with the name of its board. */
export interface TodayCard {
	id: string;
	board_id: string;
	board_name: string;
	column_id: string;
	type: CardType;
	title: string;
	/** An ISO time in UTC, or null. */
	due_at: string | null;
	/** True when it has a due date that has passed. */
	overdue: boolean;
	assignee_ids: string[];
	items_total: number;
	items_checked: number;
}

/** Today, already in order. `more` is true when a bigger `limit` would show more. */
export interface Today {
	cards: TodayCard[];
	/** How many cards are on the list in all, and how many are shown. */
	total: number;
	shown: number;
	more: boolean;
}

export interface NewMember {
	member: Member;
	join_code: string;
	join_code_expires_at: string;
}

export interface JoinCode {
	join_code: string;
	join_code_expires_at: string;
}

/** An RFC 9457 problem: what the server sends when it says no. */
export class ApiError extends Error {
	constructor(
		readonly status: number,
		readonly slug: string,
		readonly title: string,
		readonly retryAfter?: number
	) {
		super(title);
	}
}

/** Every endpoint the app calls. A test checks each one against the server's published schema. */
export const ENDPOINTS = [
	['get', '/healthz'],
	['get', '/api/v1/features'],
	['get', '/api/v1/setup/status'],
	['post', '/api/v1/setup'],
	['post', '/api/v1/auth/login'],
	['post', '/api/v1/auth/logout'],
	['get', '/api/v1/auth/me'],
	['post', '/api/v1/auth/password'],
	['put', '/api/v1/auth/me/appearance'],
	['put', '/api/v1/auth/me/color'],
	['get', '/api/v1/members'],
	['post', '/api/v1/members'],
	['post', '/api/v1/members/{member_id}/join-code'],
	['patch', '/api/v1/members/{member_id}'],
	['delete', '/api/v1/members/{member_id}'],
	['put', '/api/v1/members/{member_id}/picture'],
	['get', '/api/v1/members/{member_id}/picture'],
	['delete', '/api/v1/members/{member_id}/picture'],
	['post', '/api/v1/join'],
	['get', '/api/v1/events/stream'],
	['get', '/api/v1/boards'],
	['post', '/api/v1/boards'],
	['get', '/api/v1/boards/{board_id}'],
	['patch', '/api/v1/boards/{board_id}'],
	['put', '/api/v1/boards/{board_id}/hidden'],
	['put', '/api/v1/boards/{board_id}/view'],
	['post', '/api/v1/boards/{board_id}/columns'],
	['patch', '/api/v1/boards/{board_id}/columns/{column_id}'],
	['delete', '/api/v1/boards/{board_id}/columns/{column_id}'],
	['get', '/api/v1/boards/{board_id}/cards'],
	['post', '/api/v1/boards/{board_id}/cards'],
	['get', '/api/v1/boards/{board_id}/done'],
	['get', '/api/v1/today'],
	['get', '/api/v1/cards/{card_id}'],
	['patch', '/api/v1/cards/{card_id}'],
	['post', '/api/v1/cards/{card_id}/move'],
	['put', '/api/v1/cards/{card_id}/done'],
	['put', '/api/v1/cards/{card_id}/hidden'],
	['post', '/api/v1/cards/{card_id}/items'],
	['patch', '/api/v1/cards/{card_id}/items/{item_id}'],
	['delete', '/api/v1/cards/{card_id}/items/{item_id}'],
	['put', '/api/v1/cards/{card_id}/items/{item_id}/checked'],
	['post', '/api/v1/cards/{card_id}/next-trip']
] as const;

async function request<T>(method: string, path: string, body?: unknown, file?: Blob): Promise<T> {
	let response: Response;
	try {
		response = await fetch(path, {
			method,
			credentials: 'same-origin',
			// A picture goes as its own bytes, under its own type; everything else is JSON.
			headers: file ? { 'Content-Type': file.type } : body === undefined ? undefined : { 'Content-Type': 'application/json' },
			body: file ?? (body === undefined ? undefined : JSON.stringify(body))
		});
	} catch {
		throw new ApiError(0, 'offline', 'Cannot reach the server. Check your connection.');
	}
	if (response.status === 204) return undefined as T;
	let payload: unknown = null;
	try {
		payload = await response.json();
	} catch {
		// not JSON: fall through to the generic message below
	}
	if (!response.ok) {
		const problem = (payload ?? {}) as { type?: string; title?: string };
		const slug = (problem.type ?? '').split('/').pop() ?? '';
		const wait = Number(response.headers.get('Retry-After'));
		throw new ApiError(
			response.status,
			slug,
			problem.title ?? 'Something went wrong. Please try again.',
			Number.isFinite(wait) && wait > 0 ? wait : undefined
		);
	}
	return payload as T;
}

export const api = {
	features: () => request<{ features: Record<string, boolean> }>('GET', '/api/v1/features'),
	setupStatus: () => request<{ needs_setup: boolean }>('GET', '/api/v1/setup/status'),
	setup: (body: {
		code: string;
		household_name: string;
		name: string;
		password: string;
		tz: string;
	}) => request<Me>('POST', '/api/v1/setup', body),
	login: (name: string, password: string) =>
		request<Me>('POST', '/api/v1/auth/login', { name, password }),
	logout: () => request<void>('POST', '/api/v1/auth/logout'),
	me: () => request<Me>('GET', '/api/v1/auth/me'),
	changePassword: (current_password: string, new_password: string) =>
		request<void>('POST', '/api/v1/auth/password', { current_password, new_password }),
	members: () => request<Member[]>('GET', '/api/v1/members'),
	addMember: (name: string, role: Role, tz: string) =>
		request<NewMember>('POST', '/api/v1/members', { name, role, tz }),
	newJoinCode: (id: string) => request<JoinCode>('POST', `/api/v1/members/${id}/join-code`),
	promote: (id: string) => request<Member>('PATCH', `/api/v1/members/${id}`, { role: 'adult' }),
	remove: (id: string) => request<void>('DELETE', `/api/v1/members/${id}`),
	join: (code: string, password: string) =>
		request<Me>('POST', '/api/v1/join', { code, password }),

	// Profile pictures (the "pictures" switch): only your own can be changed.
	setPicture: (memberId: string, file: Blob) =>
		request<Member>('PUT', `/api/v1/members/${memberId}/picture`, undefined, file),
	removePicture: (memberId: string) => request<void>('DELETE', `/api/v1/members/${memberId}/picture`),

	// Your own look and colour (the "appearance" switch).
	setAppearance: (appearance: Appearance) =>
		request<Appearance>('PUT', '/api/v1/auth/me/appearance', appearance),
	setColor: (color: PersonColor) => request<Member>('PUT', '/api/v1/auth/me/color', { color }),

	// Boards. Hidden boards are left out of the list unless asked for.
	boards: (includeHidden = false) =>
		request<Board[]>('GET', `/api/v1/boards${includeHidden ? '?include_hidden=true' : ''}`),
	addBoard: (board: NewBoard) => request<BoardDetail>('POST', '/api/v1/boards', board),
	board: (id: string) => request<BoardDetail>('GET', `/api/v1/boards/${id}`),
	changeBoard: (id: string, changes: BoardChanges) =>
		request<Board>('PATCH', `/api/v1/boards/${id}`, changes),
	hideBoard: (id: string, hidden: boolean) =>
		request<Board>('PUT', `/api/v1/boards/${id}/hidden`, { hidden }),
	/** `null` goes back to the view the board's kind gives. */
	chooseView: (id: string, view: BoardView | null) =>
		request<Board>('PUT', `/api/v1/boards/${id}/view`, { view }),

	// Columns. A column holding cards cannot be deleted; whether it is the done column is fixed when made.
	addColumn: (boardId: string, name: string, isDone = false) =>
		request<Column>('POST', `/api/v1/boards/${boardId}/columns`, { name, is_done: isDone }),
	changeColumn: (boardId: string, columnId: string, changes: { name?: string; position?: number }) =>
		request<Column>('PATCH', `/api/v1/boards/${boardId}/columns/${columnId}`, changes),
	deleteColumn: (boardId: string, columnId: string) =>
		request<void>('DELETE', `/api/v1/boards/${boardId}/columns/${columnId}`),

	// Cards. The list holds the open ones, in column order then position.
	cards: (boardId: string, includeHidden = false) =>
		request<Card[]>('GET', `/api/v1/boards/${boardId}/cards${includeHidden ? '?include_hidden=true' : ''}`),
	addCard: (boardId: string, card: NewCard) =>
		request<CardDetail>('POST', `/api/v1/boards/${boardId}/cards`, card),
	card: (id: string) => request<CardDetail>('GET', `/api/v1/cards/${id}`),
	changeCard: (id: string, changes: CardChanges) =>
		request<CardDetail>('PATCH', `/api/v1/cards/${id}`, changes),
	/** `index` is the place in the column, from 0; left out, the end. */
	moveCard: (id: string, columnId: string, index?: number) =>
		request<CardDetail>('POST', `/api/v1/cards/${id}/move`, { column_id: columnId, index }),
	setDone: (id: string, done: boolean) =>
		request<CardDetail>('PUT', `/api/v1/cards/${id}/done`, { done }),
	hideCard: (id: string, hidden: boolean) =>
		request<Card>('PUT', `/api/v1/cards/${id}/hidden`, { hidden }),
	/** A new trip card that starts with the items not ticked on this one (409 if this is not a trip). */
	nextTrip: (cardId: string, title: string) =>
		request<CardDetail>('POST', `/api/v1/cards/${cardId}/next-trip`, { title }),
	doneList: (boardId: string, options: { limit?: number; cursor?: string; includeHidden?: boolean } = {}) => {
		const query = new URLSearchParams();
		if (options.limit !== undefined) query.set('limit', String(options.limit));
		if (options.cursor) query.set('cursor', options.cursor);
		if (options.includeHidden) query.set('include_hidden', 'true');
		const text = query.toString();
		return request<DonePage>('GET', `/api/v1/boards/${boardId}/done${text ? `?${text}` : ''}`);
	},

	/** Your list for today, in the server's order; a bigger `limit` (up to 100) shows more of it. */
	today: (limit?: number) => request<Today>('GET', `/api/v1/today${limit === undefined ? '' : `?limit=${limit}`}`),

	// Checklist items.
	addItem: (cardId: string, text: string, position?: number) =>
		request<ChecklistItem>('POST', `/api/v1/cards/${cardId}/items`, { text, position }),
	changeItem: (cardId: string, itemId: string, changes: { text?: string; position?: number }) =>
		request<ChecklistItem>('PATCH', `/api/v1/cards/${cardId}/items/${itemId}`, changes),
	deleteItem: (cardId: string, itemId: string) =>
		request<void>('DELETE', `/api/v1/cards/${cardId}/items/${itemId}`),
	/** Sets the state rather than flipping it, so sending it twice does no harm. */
	checkItem: (cardId: string, itemId: string, checked: boolean) =>
		request<ChecklistItem>('PUT', `/api/v1/cards/${cardId}/items/${itemId}/checked`, { checked })
};

/** The plain-words message to show for an error. */
export function describe(error: unknown): string {
	if (error instanceof ApiError) {
		if (error.status === 429 && error.retryAfter) {
			const minutes = Math.ceil(error.retryAfter / 60);
			return `Too many tries. Please wait ${minutes <= 1 ? 'a minute' : `${minutes} minutes`} and try again.`;
		}
		return error.title;
	}
	return 'Something went wrong. Please try again.';
}

export function browserTimezone(): string {
	try {
		return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
	} catch {
		return 'UTC';
	}
}

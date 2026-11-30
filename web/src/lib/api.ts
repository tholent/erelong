/** The web app talks to the server only through the public API (P8). */

export type Role = 'adult' | 'member';

export interface Member {
	id: string;
	name: string;
	role: Role;
	tz: string;
	/** True until the person has used their join code and chosen a password. */
	pending: boolean;
}

export interface Household {
	id: string;
	name: string;
}

export interface Me {
	member: Member;
	household: Household;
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
	['get', '/api/v1/members'],
	['post', '/api/v1/members'],
	['post', '/api/v1/members/{member_id}/join-code'],
	['patch', '/api/v1/members/{member_id}'],
	['delete', '/api/v1/members/{member_id}'],
	['post', '/api/v1/join'],
	['get', '/api/v1/events/stream']
] as const;

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
	let response: Response;
	try {
		response = await fetch(path, {
			method,
			credentials: 'same-origin',
			headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
			body: body === undefined ? undefined : JSON.stringify(body)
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
		request<Me>('POST', '/api/v1/join', { code, password })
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

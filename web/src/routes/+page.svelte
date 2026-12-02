<script lang="ts">
	import { onMount } from 'svelte';
	import { api, browserTimezone, describe, type Member, type Role } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import Feature from '#lib/Feature.svelte';
	import { isOn } from '#lib/features.ts';
	import { read } from '#lib/offline/index.ts';

	let members = $state<Member[]>([]);
	let error = $state('');
	let newName = $state('');
	let newRole = $state<Role>('member');
	let busy = $state(false);
	let sharing = $state<{ name: string; code: string } | null>(null);
	let removing = $state<string | null>(null);
	// Leaving this phone's ticks behind is asked about first: 'out' signs out, 'wipe' removes saved data.
	let leaving = $state<'out' | 'wipe' | null>(null);
	let wiped = $state(false);

	const me = $derived(app.me?.member);
	const isAdult = $derived(me?.role === 'adult');
	const joinLink = $derived(
		sharing ? `${location.origin}/join#code=${encodeURIComponent(sharing.code)}` : ''
	);

	async function refresh() {
		try {
			members = await read('members', () => api.members());
		} catch (problem) {
			error = describe(problem);
		}
	}

	onMount(refresh);

	async function attempt(work: () => Promise<void>) {
		busy = true;
		error = '';
		try {
			await work();
		} catch (problem) {
			error = describe(problem);
		} finally {
			busy = false;
		}
	}

	const add = (event: SubmitEvent) => {
		event.preventDefault();
		return attempt(async () => {
			const added = await api.addMember(newName, newRole, browserTimezone());
			sharing = { name: added.member.name, code: added.join_code };
			newName = '';
			newRole = 'member';
			await refresh();
		});
	};

	const newCode = (member: Member) =>
		attempt(async () => {
			const issued = await api.newJoinCode(member.id);
			sharing = { name: member.name, code: issued.join_code };
		});

	const promote = (member: Member) =>
		attempt(async () => {
			await api.promote(member.id);
			await refresh();
		});

	const remove = (member: Member) =>
		attempt(async () => {
			await api.remove(member.id);
			removing = null;
			if (sharing?.name === member.name) sharing = null;
			await refresh();
		});

	const lost = $derived(
		app.waiting === 1 ? '1 tick has not' : `${app.waiting} ticks have not`
	);

	function signOut() {
		if (app.waiting > 0) leaving = 'out';
		else void app.signOut();
	}

	async function wipe() {
		leaving = null;
		await app.clearOfflineData();
		wiped = true;
	}

	async function copy(text: string) {
		try {
			await navigator.clipboard.writeText(text);
		} catch {
			// the text is on screen to select by hand
		}
	}
</script>

<svelte:head><title>{app.me?.household.name ?? 'Home'} · erelong</title></svelte:head>

<h1>{app.me?.household.name}</h1>
<p class="hint">Signed in as {me?.name}.</p>

{#if error}<p class="error" role="alert">{error}</p>{/if}

<Feature name="today">
	<p><a class="button" href="/today">Today</a></p>
</Feature>

<Feature name="boards">
	<p><a class="button" href="/boards">Boards</a></p>
</Feature>

<Feature name="sharing">
	<p><a class="button" href="/sharing">Who sees what</a></p>
</Feature>

<section aria-labelledby="members-heading">
	<h2 id="members-heading">Who is here</h2>
	<ul class="members">
		{#each members as member (member.id)}
			<li>
				<div class="who">
					<strong>{member.name}</strong>
					<span class="hint">
						{member.role === 'adult' ? 'Adult' : 'Member'}{member.pending ? ' · has not joined yet' : ''}
					</span>
				</div>
				{#if isAdult}
					<div class="row">
						{#if member.pending}
							<button class="quiet" disabled={busy} onclick={() => newCode(member)}>New join code</button>
						{/if}
						{#if member.role === 'member'}
							<button class="quiet" disabled={busy} onclick={() => promote(member)}>Make an adult</button>
							{#if removing === member.id}
								<button class="danger" disabled={busy} onclick={() => remove(member)}>
									Yes, remove {member.name}
								</button>
								<button class="quiet" onclick={() => (removing = null)}>Keep</button>
							{:else}
								<button class="quiet" disabled={busy} onclick={() => (removing = member.id)}>Remove</button>
							{/if}
						{/if}
					</div>
				{/if}
			</li>
		{/each}
	</ul>
</section>

{#if sharing}
	<section class="notice" aria-labelledby="share-heading">
		<h2 id="share-heading">Join code for {sharing.name}</h2>
		<p class="code" aria-label="Join code">{sharing.code}</p>
		<p>
			Give them this code, or the link below. They choose their own password, so you never need to
			know it. The code works once and runs out in a week. It will not be shown again.
		</p>
		<p class="link">{joinLink}</p>
		<div class="row">
			<button class="quiet" onclick={() => copy(sharing?.code ?? '')}>Copy code</button>
			<button class="quiet" onclick={() => copy(joinLink)}>Copy link</button>
			<button class="quiet" onclick={() => (sharing = null)}>Done</button>
		</div>
	</section>
{/if}

{#if isAdult}
	<section aria-labelledby="add-heading">
		<h2 id="add-heading">Add someone</h2>
		<form onsubmit={add}>
			<div class="field">
				<label for="new-name">Name</label>
				<input id="new-name" type="text" required maxlength="100" bind:value={newName} />
			</div>
			<fieldset class="field">
				<legend>They are</legend>
				<label class="choice"><input type="radio" bind:group={newRole} value="member" /> A member</label>
				<label class="choice"><input type="radio" bind:group={newRole} value="adult" /> An adult</label>
			</fieldset>
			<button type="submit" disabled={busy}>Add</button>
		</form>
	</section>
{/if}

{#if leaving}
	<section class="notice" aria-labelledby="leave-heading">
		<h2 id="leave-heading">Ticks not sent yet</h2>
		<p>
			{lost} reached the server yet.
			{leaving === 'out' ? 'Sign out and lose them?' : 'Remove them and the saved data?'}
		</p>
		<div class="row">
			{#if leaving === 'out'}
				<button class="danger" onclick={() => app.signOut()}>Sign out</button>
				<button class="quiet" onclick={() => (leaving = null)}>Stay signed in</button>
			{:else}
				<button class="danger" onclick={wipe}>Remove</button>
				<button class="quiet" onclick={() => (leaving = null)}>Keep them</button>
			{/if}
		</div>
	</section>
{/if}

<footer>
	<a class="button quiet" href="/account">Your account</a>
	{#if isOn(app.features, 'offline')}
		<button
			class="quiet"
			onclick={() => (app.waiting > 0 ? (leaving = 'wipe') : wipe())}
		>
			Remove saved data from this phone
		</button>
	{/if}
	<button class="quiet" onclick={signOut}>Sign out</button>
</footer>
{#if wiped}<p class="hint" role="status">Saved data removed from this phone.</p>{/if}

<style>
	section {
		margin-top: 2rem;
	}

	.members {
		list-style: none;
		margin: 0;
		padding: 0;
	}

	.members li {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 0.5rem 1rem;
		align-items: center;
		padding: 0.75rem 0;
		border-bottom: 1px solid var(--line);
	}

	.who {
		display: flex;
		flex-direction: column;
	}

	.code {
		font-family: ui-monospace, 'SF Mono', Menlo, Consolas, monospace;
		font-size: 1.5rem;
		letter-spacing: 0.08em;
		margin: 0.25rem 0 0.75rem;
		user-select: all;
	}

	.link {
		overflow-wrap: anywhere;
		color: var(--muted);
		font-size: 0.95rem;
	}

	fieldset {
		border: 0;
		padding: 0;
		margin: 0 0 1rem;
	}

	legend {
		font-weight: 600;
		padding: 0;
		margin-bottom: 0.25rem;
	}

	.choice {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-weight: 400;
		min-height: 2.75rem;
	}

	footer {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-top: 3rem;
		padding-top: 1rem;
		border-top: 1px solid var(--line);
	}
</style>

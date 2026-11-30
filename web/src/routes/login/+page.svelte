<script lang="ts">
	import { api, describe } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';

	let name = $state('');
	let password = $state('');
	let error = $state('');
	let busy = $state(false);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		error = '';
		try {
			app.signIn(await api.login(name, password));
		} catch (problem) {
			error = describe(problem);
			password = '';
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Sign in · erelong</title></svelte:head>

<h1>Sign in</h1>
<form onsubmit={submit}>
	<div class="field">
		<label for="name">Your name</label>
		<input id="name" type="text" autocomplete="username" autocapitalize="words" required bind:value={name} />
	</div>
	<div class="field">
		<label for="password">Password</label>
		<input id="password" type="password" autocomplete="current-password" required bind:value={password} />
	</div>
	{#if error}<p class="error" role="alert">{error}</p>{/if}
	<button type="submit" disabled={busy}>Sign in</button>
</form>
<p class="aside">Been given a join code? <a href="/join">Join your household</a>.</p>

<style>
	.aside {
		margin-top: 1.5rem;
		color: var(--muted);
	}
</style>

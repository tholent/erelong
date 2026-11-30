<script lang="ts">
	import { onMount } from 'svelte';
	import { api, describe } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';

	let code = $state('');
	let password = $state('');
	let again = $state('');
	let error = $state('');
	let busy = $state(false);

	// A shared join link carries the code after the "#", which the browser never sends to the server.
	onMount(() => {
		const fromLink = new URLSearchParams(location.hash.slice(1)).get('code');
		if (fromLink) {
			code = fromLink;
			history.replaceState(null, '', location.pathname);
		}
	});

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		if (password !== again) {
			error = 'The two passwords are not the same.';
			return;
		}
		busy = true;
		try {
			app.signIn(await api.join(code, password));
		} catch (problem) {
			error = describe(problem);
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Join · erelong</title></svelte:head>

<h1>Join your household</h1>
<p>An adult in your household gave you a join code. Enter it and choose your own password.</p>
<form onsubmit={submit}>
	<div class="field">
		<label for="code">Join code</label>
		<input
			id="code"
			type="text"
			autocomplete="off"
			autocapitalize="characters"
			spellcheck="false"
			required
			bind:value={code}
		/>
	</div>
	<div class="field">
		<label for="password">Choose a password</label>
		<p class="hint" id="password-hint">At least 10 characters. Nobody else will know it.</p>
		<input
			id="password"
			type="password"
			autocomplete="new-password"
			required
			minlength="10"
			maxlength="128"
			aria-describedby="password-hint"
			bind:value={password}
		/>
	</div>
	<div class="field">
		<label for="again">Type it again</label>
		<input id="again" type="password" autocomplete="new-password" required bind:value={again} />
	</div>
	{#if error}<p class="error" role="alert">{error}</p>{/if}
	<button type="submit" disabled={busy}>Join</button>
</form>
<p class="aside">Already joined? <a href="/login">Sign in</a>.</p>

<style>
	.aside {
		margin-top: 1.5rem;
		color: var(--muted);
	}
</style>

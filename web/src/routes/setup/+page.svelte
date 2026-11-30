<script lang="ts">
	import { api, browserTimezone, describe } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';

	let code = $state('');
	let householdName = $state('');
	let name = $state('');
	let password = $state('');
	let error = $state('');
	let busy = $state(false);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		error = '';
		try {
			app.signIn(
				await api.setup({
					code,
					household_name: householdName,
					name,
					password,
					tz: browserTimezone()
				})
			);
		} catch (problem) {
			error = describe(problem);
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Set up · erelong</title></svelte:head>

<h1>Set up your household</h1>
<p>
	This erelong has no household yet. The first person to set it up becomes an adult and can add
	everyone else.
</p>
<form onsubmit={submit}>
	<div class="field">
		<label for="code">Setup code</label>
		<p class="hint" id="code-hint">
			The server prints it in its log when it starts. With Docker Compose, run
			<code>docker compose logs erelong</code> and look for “setup code”.
		</p>
		<input
			id="code"
			type="text"
			autocomplete="off"
			autocapitalize="characters"
			spellcheck="false"
			required
			aria-describedby="code-hint"
			bind:value={code}
		/>
	</div>
	<div class="field">
		<label for="household">Household name</label>
		<input id="household" type="text" required maxlength="100" bind:value={householdName} />
	</div>
	<div class="field">
		<label for="name">Your name</label>
		<input id="name" type="text" autocomplete="username" required maxlength="100" bind:value={name} />
	</div>
	<div class="field">
		<label for="password">Password</label>
		<p class="hint" id="password-hint">At least 10 characters. A few ordinary words works well.</p>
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
	{#if error}<p class="error" role="alert">{error}</p>{/if}
	<button type="submit" disabled={busy}>Create household</button>
</form>

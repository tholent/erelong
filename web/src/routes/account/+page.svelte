<script lang="ts">
	import { api, describe } from '#lib/api.ts';

	let current = $state('');
	let next = $state('');
	let again = $state('');
	let error = $state('');
	let done = $state(false);
	let busy = $state(false);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		done = false;
		if (next !== again) {
			error = 'The two new passwords are not the same.';
			return;
		}
		busy = true;
		try {
			await api.changePassword(current, next);
			current = next = again = '';
			done = true;
		} catch (problem) {
			error = describe(problem);
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Your password · erelong</title></svelte:head>

<p><a href="/">← Back</a></p>
<h1>Change your password</h1>
<p>Any other place you are signed in will be signed out.</p>
<form onsubmit={submit}>
	<div class="field">
		<label for="current">Current password</label>
		<input id="current" type="password" autocomplete="current-password" required bind:value={current} />
	</div>
	<div class="field">
		<label for="new">New password</label>
		<p class="hint" id="new-hint">At least 10 characters.</p>
		<input
			id="new"
			type="password"
			autocomplete="new-password"
			required
			minlength="10"
			maxlength="128"
			aria-describedby="new-hint"
			bind:value={next}
		/>
	</div>
	<div class="field">
		<label for="again">New password again</label>
		<input id="again" type="password" autocomplete="new-password" required bind:value={again} />
	</div>
	{#if error}<p class="error" role="alert">{error}</p>{/if}
	{#if done}<p role="status">Your password is changed.</p>{/if}
	<button type="submit" disabled={busy}>Change password</button>
</form>

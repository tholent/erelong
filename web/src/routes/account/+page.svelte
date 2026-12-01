<script lang="ts">
	import { onMount } from 'svelte';
	import { api, describe } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import Avatar from '#lib/Avatar.svelte';
	import Feature from '#lib/Feature.svelte';
	import {
		ACCENTS,
		ACCENT_NAMES,
		COLOR_NAMES,
		DEFAULT_APPEARANCE,
		LOOKS,
		LOOK_NAMES,
		MODES,
		MODE_NAMES,
		PERSON_COLORS
	} from '#lib/look.ts';

	let current = $state('');
	let next = $state('');
	let again = $state('');
	let error = $state('');
	let done = $state(false);
	let busy = $state(false);

	// How erelong looks: each change is saved at once, and the page re-skins before the server answers.
	const mine = app.me?.appearance ?? DEFAULT_APPEARANCE;
	let look = $state(mine.look);
	let accent = $state(mine.accent);
	let mode = $state(mine.mode);
	let color = $state(app.me?.member.color ?? 'stone');
	let lookError = $state('');
	let looksSaved = $state(false);

	async function save(change: () => Promise<void>) {
		lookError = '';
		looksSaved = false;
		try {
			await change();
			looksSaved = true;
		} catch (problem) {
			lookError = describe(problem);
			// the app has put the old choice back; so must the buttons
			look = app.me?.appearance.look ?? look;
			accent = app.me?.appearance.accent ?? accent;
			mode = app.me?.appearance.mode ?? mode;
			color = app.me?.member.color ?? color;
		}
	}

	const saveLook = () => save(() => app.chooseLook({ look, accent, mode }));
	const saveColor = () => save(() => app.chooseColor(color));

	// On your phone: Android browsers offer a one-tap install by firing this event; iPhone never does.
	interface InstallPrompt extends Event {
		prompt(): Promise<unknown>;
	}
	let installPrompt = $state<InstallPrompt | null>(null);

	onMount(() => {
		const keep = (event: Event) => {
			event.preventDefault();
			installPrompt = event as InstallPrompt;
		};
		const gone = () => (installPrompt = null);
		window.addEventListener('beforeinstallprompt', keep);
		window.addEventListener('appinstalled', gone);
		return () => {
			window.removeEventListener('beforeinstallprompt', keep);
			window.removeEventListener('appinstalled', gone);
		};
	});

	async function install() {
		const asked = installPrompt;
		installPrompt = null;
		await asked?.prompt();
	}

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

<svelte:head><title>Your account · erelong</title></svelte:head>

<p><a href="/">← Back</a></p>
<h1>Your account</h1>

<Feature name="appearance">
	<section aria-labelledby="looks-heading">
		<h2 id="looks-heading">How erelong looks</h2>
		<p>These choices are yours alone. They follow you to any phone or computer you sign in on.</p>
		<div class="choosers">
			<fieldset>
				<legend>Look</legend>
				<div class="seg">
					{#each LOOKS as value (value)}
						<label>
							<input type="radio" name="look" {value} bind:group={look} onchange={saveLook} />
							<span>{LOOK_NAMES[value]}</span>
						</label>
					{/each}
				</div>
			</fieldset>
			<fieldset>
				<legend>Accent</legend>
				<div class="seg">
					{#each ACCENTS as value (value)}
						<label>
							<input type="radio" name="accent" {value} bind:group={accent} onchange={saveLook} />
							<span><i class="a-{value}"></i>{ACCENT_NAMES[value]}</span>
						</label>
					{/each}
				</div>
			</fieldset>
			<fieldset>
				<legend>Light or dark</legend>
				<div class="seg">
					{#each MODES as value (value)}
						<label>
							<input type="radio" name="mode" {value} bind:group={mode} onchange={saveLook} />
							<span>{MODE_NAMES[value]}</span>
						</label>
					{/each}
				</div>
				<p class="hint">Auto follows your device.</p>
			</fieldset>
			<fieldset>
				<legend>Your colour</legend>
				<div class="picks">
					{#each PERSON_COLORS as value (value)}
						<label>
							<input type="radio" name="color" {value} bind:group={color} onchange={saveColor} />
							<span class="pick">
								<span aria-hidden="true"><Avatar name={app.me?.member.name ?? ''} color={value} size="2.5rem" /></span>
								<span class="swatch-name">{COLOR_NAMES[value]}</span>
							</span>
						</label>
					{/each}
				</div>
				<p class="hint">Shown beside your initial, to everyone in the household.</p>
			</fieldset>
		</div>
		{#if lookError}<p class="error" role="alert">{lookError}</p>{/if}
		{#if looksSaved}<p role="status">Saved.</p>{/if}
	</section>
</Feature>

<Feature name="install">
	<section aria-labelledby="phone-heading">
		<h2 id="phone-heading">On your phone</h2>
		<p>Put erelong on your home screen so it opens like any other app.</p>
		<ul class="steps">
			<li><strong>iPhone:</strong> tap Share, then Add to Home Screen.</li>
			<li><strong>Android:</strong> open the browser menu, then tap Install app.</li>
		</ul>
		{#if installPrompt}
			<button type="button" onclick={install}>Install erelong</button>
		{/if}
		<p class="hint">Your phone only allows this on a secure address, one that starts with https. The same goes for using erelong with no signal.</p>
	</section>
</Feature>

<h2>Change your password</h2>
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

<style>
	section {
		margin-bottom: var(--s6);
	}

	.steps {
		padding-left: var(--s5);
	}

	.choosers {
		display: grid;
		gap: var(--s4);
		margin-bottom: var(--s4);
	}

	fieldset {
		border: none;
		margin: 0;
		padding: 0;
		min-width: 0;
	}

	legend {
		font-weight: 600;
		padding: 0;
		margin-bottom: var(--s2);
	}

	.picks {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1);
	}

	.picks label {
		position: relative;
		margin: 0;
		font-weight: 400;
	}

	.picks input {
		position: absolute;
		opacity: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		cursor: pointer;
	}

	.pick {
		display: grid;
		justify-items: center;
		gap: var(--s1);
		min-width: var(--touch);
		padding: var(--s2);
		border: 1.5px solid transparent;
		border-radius: var(--radius);
		font-size: 0.85rem;
		color: var(--muted);
	}

	.picks input:checked + .pick {
		border-color: var(--edge);
		background: var(--card);
		color: var(--ink);
		font-weight: 600;
	}

	.picks input:focus-visible + .pick {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}
</style>

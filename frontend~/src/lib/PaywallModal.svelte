<script lang="ts">
	import { t } from '$lib/i18n';
	import { paywallPackages, closePaywall, type CreditPackage } from '$lib/stores/paywall';
	import { openBot } from '$lib/credits';

	let opening = false;
	let error = '';

	// Known pack ids have localized display names; unknown ids fall back to the API title.
	const KNOWN_PACKS = ['start', 'pro', 'agency'];
	$: packName = (p: CreditPackage) =>
		KNOWN_PACKS.includes(p.id) ? $t('lp.pack.' + p.id) : p.title;

	async function buy() {
		opening = true;
		error = '';
		const err = await openBot();
		opening = false;
		if (err) error = err;
		else closePaywall();
	}

	function onKeydown(e: KeyboardEvent) {
		if (e.key === 'Escape') closePaywall();
	}
</script>

<svelte:window on:keydown={onKeydown} />

{#if $paywallPackages}
	<div
		class="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/70"
		role="presentation"
		on:click|self={closePaywall}
	>
		<div
			class="bg-gray-900 border border-gray-800 rounded-2xl w-full max-w-2xl p-6 shadow-2xl"
			role="dialog"
			aria-modal="true"
			aria-labelledby="paywall-title"
		>
			<div class="flex items-start justify-between gap-4 mb-4">
				<div>
					<h2 id="paywall-title" class="font-display text-xl font-bold text-gray-100">
						{$t('pw.title')}
					</h2>
					<p class="text-sm text-gray-400 mt-1">{$t('pw.subtitle')}</p>
				</div>
				<button
					on:click={closePaywall}
					aria-label={$t('pw.close')}
					class="text-gray-400 hover:text-gray-100 text-xl leading-none px-2 py-1 rounded-lg hover:bg-gray-800 transition-colors"
				>×</button>
			</div>

			{#if error}
				<div class="bg-red-900/40 border border-red-700 rounded-xl px-4 py-3 text-sm text-red-300 mb-4">{error}</div>
			{/if}

			<div class="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
				{#each $paywallPackages as p}
					<div class="rounded-2xl p-5 border {p.id === 'pro' ? 'border-vyud-blue bg-vyud-blue/10 relative' : 'border-gray-800 bg-gray-800/40'}">
						{#if p.id === 'pro'}
							<span class="absolute -top-3 left-1/2 -translate-x-1/2 bg-vyud-blue text-white text-xs font-semibold px-3 py-1 rounded-full">{$t('cr.packages.popular')}</span>
						{/if}
						<div class="font-semibold text-gray-100">{packName(p)}</div>
						<div class="mt-2 text-2xl font-bold text-gray-100">{p.stars} ⭐</div>
						<div class="mt-1 text-sm font-medium text-vyud-blue">{p.credits} {$t('cr.packages.credits')}</div>
					</div>
				{/each}
			</div>

			<button
				on:click={buy}
				disabled={opening}
				class="w-full bg-vyud-blue hover:bg-vyud-blue-dark disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors"
			>
				{opening ? $t('cr.connect.opening') : $t('pw.buyCredits')}
			</button>
		</div>
	</div>
{/if}

<script lang="ts">
	import { onMount } from 'svelte';
	import { trackEvent } from '$lib/analytics';
	import { lang } from '$lib/i18n';
	let L: any;
	$: L = $lang === 'ru'
		? {
			title: 'Тарифы и оплата', subtitle: 'Перевод для ЦА (Казахстан, Узбекистан, Кыргызстан, Таджикистан), счёт в USD или Telegram Stars',
			close: 'закрыть', closeCap: 'Закрыть', cancel: 'Отмена', popular: 'Популярный', credits: 'кредитов',
			quotaError: 'Не удалось загрузить квоты. Возможно, миграция БД ещё не применена.',
			invoiceLogin: 'Войдите в аккаунт, чтобы отправить заявку.', invoiceFail: 'Не удалось создать заявку.',
			invoiceSent: 'Заявка отправлена!', networkErr: 'Ошибка сети. Попробуйте снова.',
			starsLogin: 'Войдите и привяжите Telegram для оплаты через Stars.',
			linkCopied: 'Ссылка скопирована в буфер обмена!', linkCopyFail: 'Не удалось скопировать ссылку.',
			currentTier: 'Текущий тариф', activeUntil: 'Активен до', textsMo: 'Текстов в месяц', plansMo: 'Планы контента в месяц',
			imagesMo: 'Картинок в месяц', channels: 'Каналы', loadingQuotas: 'Загружаем квоты…', loadingPlans: 'Загружаем тарифы…',
			tgBindTitle: '🔗 Привяжите Telegram — уведомления о выходе постов и быстрый доступ с телефона',
			connectBot: 'Подключите бота', tgBindBody: 'будем присылать уведомления о публикациях. Там же можно оплачивать через Telegram Stars в 2 тапа.',
			copyInvite: '📋 Скопировать ссылку-приглашение', openBot: 'Открыть бота', perMonth: ' / мес', perMo: '/мес',
			bankBtn: '🏦 Перевод / счёт (Kaspi, Payme, Click, KG / TJ)',
			instantTitle: 'Мгновенная активация', instantBody: 'Telegram Stars активирует тариф сразу. Переводы (Kaspi, Payme, Click, KG/TJ) подтверждаем вручную за 15–30 минут в рабочее время.',
			localPayTitle: 'Оплата для ЦА', localPayBody: 'Kaspi, Halyk (Казахстан), Payme, Click (Узбекистан), переводы из Кыргызстана и Таджикистана, безналичный счёт для юрлиц — по заявке.',
			autoRenewTitle: 'Автопродление', autoRenewBody: 'Подписки продлеваются автоматически. Отмена — в любой момент в боте или кабинете.',
			invoiceTitle: '🏦 Оплата переводом / счётом',
			invoiceIntro: 'оставьте заявку, мы вышлем реквизиты (Kaspi, Halyk, Payme, Click, перевод из Кыргызстана / Таджикистана или инвойс для юрлица).',
			currency: 'Валюта', optKzt: 'KZT — тенге (Казахстан)', optUzs: "UZS — сум (Узбекистан)", optUsd: 'USD — перевод (KG / TJ / мир) или счёт',
			contact: 'Контакт (телефон или @username)', contactPh: '+7 7XX XXX-XX-XX или @username',
			comment: 'Комментарий (необязательно)', commentPh: 'Например: оплата с Kaspi, нужен счёт',
			amount: 'Сумма', sending: 'Отправляем…', submitRequest: 'Отправить заявку'
		}
		: {
			title: 'Pricing & payment', subtitle: 'Bank transfer for the local audience (Kazakhstan, Uzbekistan, Kyrgyzstan, Tajikistan), invoice in USD or Telegram Stars',
			close: 'close', closeCap: 'Close', cancel: 'Cancel', popular: 'Popular', credits: 'credits',
			quotaError: 'Failed to load quotas. The DB migration may not be applied yet.',
			invoiceLogin: 'Log in to submit a request.', invoiceFail: 'Failed to create the request.',
			invoiceSent: 'Request sent!', networkErr: 'Network error. Please try again.',
			starsLogin: 'Log in and link Telegram to pay with Stars.',
			linkCopied: 'Link copied to clipboard!', linkCopyFail: 'Failed to copy the link.',
			currentTier: 'Current tier', activeUntil: 'Active until', textsMo: 'Texts per month', plansMo: 'Content plans per month',
			imagesMo: 'Images per month', channels: 'Channels', loadingQuotas: 'Loading quotas…', loadingPlans: 'Loading plans…',
			tgBindTitle: '🔗 Link Telegram — post publish notifications and quick access from your phone',
			connectBot: 'Connect the bot', tgBindBody: 'we will send publishing notifications. You can also pay with Telegram Stars in two taps.',
			copyInvite: '📋 Copy the invite link', openBot: 'Open the bot', perMonth: ' / mo', perMo: '/mo',
			bankBtn: '🏦 Bank transfer / invoice (Kaspi, Payme, Click, KG / TJ)',
			instantTitle: 'Instant activation', instantBody: 'Telegram Stars activates the plan instantly. Bank transfers (Kaspi, Payme, Click, KG/TJ) are confirmed manually within 15–30 minutes during business hours.',
			localPayTitle: 'Local payments', localPayBody: 'Kaspi, Halyk (Kazakhstan), Payme, Click (Uzbekistan), transfers from Kyrgyzstan and Tajikistan, non-cash invoices for companies — on request.',
			autoRenewTitle: 'Auto-renewal', autoRenewBody: 'Subscriptions renew automatically. Cancel anytime in the bot or the dashboard.',
			invoiceTitle: '🏦 Pay by bank transfer / invoice',
			invoiceIntro: 'submit a request and we will send the payment details (Kaspi, Halyk, Payme, Click, a transfer from Kyrgyzstan / Tajikistan, or a company invoice).',
			currency: 'Currency', optKzt: 'KZT — tenge (Kazakhstan)', optUzs: "UZS — sum (Uzbekistan)", optUsd: 'USD — transfer (KG / TJ / worldwide) or invoice',
			contact: 'Contact (phone or @username)', contactPh: '+7 7XX XXX-XX-XX or @username',
			comment: 'Comment (optional)', commentPh: 'e.g. paying from Kaspi, need an invoice',
			amount: 'Amount', sending: 'Sending…', submitRequest: 'Submit request'
		};


	// Svelte 4 syntax only (no runes).

	let products: any[] = [];
	let providers: any = {};
	let quota: any = null;
	let subscription: any = null;
	let deepLink = 'https://t.me/VyudPublisherBot';
	let loadingProducts = true;
	let loadingQuota = false;
	let quotaError = '';
	let pageNotice = '';
	let payError = '';
	let payBusy = '';

	// Invoice request modal state
	let invoiceProduct: any = null;
	let invoiceCurrency = 'KZT';
	let invoiceContact = '';
	let invoiceComment = '';
	let invoiceError = '';
	let invoiceBusy = false;
	let invoiceSuccess = '';

	const TIER_NAMES: Record<string, string> = {
		free: 'Free',
		pro: 'Expert / Pro',
		business: 'Business'
	};

	// Order cards like the landing pricing section: pack → pro → business → credit packs.
	const PRODUCT_ORDER = ['pack_plan_30', 'sub_pro', 'sub_business', 'credits_text_100', 'credits_img_50'];
	function sortProducts(list: any[]) {
		return [...list].sort(
			(a, b) =>
				PRODUCT_ORDER.indexOf(a.id) - PRODUCT_ORDER.indexOf(b.id) ||
				String(a.id).localeCompare(String(b.id))
		);
	}

	function usd(cents: number) {
		return '$' + (cents / 100).toFixed(0);
	}

	function fmtNum(n: number) {
		return n.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US');
	}

	function fiatPrice(p: any, currency: 'USD' | 'KZT' | 'UZS') {
		if (currency === 'USD') return usd(p.price_usd_cents);
		if (currency === 'KZT') return fmtNum(p.price_kzt) + ' ₸';
		return fmtNum(p.price_uzs) + ($lang === 'ru' ? ' сум' : " so'm");
	}

	function quotaDisplay(q: any) {
		if (!q) return { used: 0, limit: 0, remaining: '—' };
		const used = (q.used_subscription || 0) + (q.used_credits || 0) + (q.used_lead_magnet || 0);
		const remaining = q.limit === -1 ? '∞' : String(Math.max(0, q.limit - used));
		return { used, limit: q.limit, remaining, extra: q.extra_credits || 0, lead: q.lead_magnet_remaining || 0 };
	}

	async function getToken(): Promise<string | null> {
		if (typeof localStorage === 'undefined') return null;
		const t = localStorage.getItem('access_token');
		return t || null;
	}

	onMount(async () => {
		try {
			const res = await fetch('/api/billing/web/catalog');
			if (res.ok) {
				const data = await res.json();
				products = sortProducts(data.products || []);
				providers = data.providers || {};
			}
		} catch (e) {
			console.error(e);
		} finally {
			loadingProducts = false;
		}
		await loadQuota();
	});

	async function loadQuota() {
		const token = await getToken();
		if (!token) return;
		loadingQuota = true;
		quotaError = '';
		try {
			const [qRes, sRes] = await Promise.all([
				fetch('/api/billing/quota', { headers: { Authorization: 'Bearer ' + token } }),
				fetch('/api/billing/subscription', { headers: { Authorization: 'Bearer ' + token } })
			]);
			if (qRes.ok) quota = await qRes.json();
			else quotaError = L.quotaError;
			if (sRes.ok) subscription = await sRes.json();
			// Deep link for Telegram binding (notifications + Stars purchases)
			const lRes = await fetch('/api/billing/link-code', {
				method: 'POST',
				headers: { Authorization: 'Bearer ' + token }
			});
			if (lRes.ok) {
				const l = await lRes.json();
				deepLink = l.deep_link || deepLink;
			}
		} catch (e) {
			console.error(e);
		} finally {
			loadingQuota = false;
		}
	}

	function openInvoiceModal(p: any) {
		invoiceProduct = p;
		invoiceCurrency = 'KZT';
		invoiceContact = '';
		invoiceComment = '';
		invoiceError = '';
		invoiceSuccess = '';
		trackEvent('billing_open_transfer', { plan: p.title || p.name || p.id, currency: 'KZT' });
	}

	function closeInvoiceModal() {
		invoiceProduct = null;
	}

	async function submitInvoice() {
		if (!invoiceProduct) return;
		const token = await getToken();
		if (!token) {
			invoiceError = L.invoiceLogin;
			return;
		}
		invoiceError = '';
		invoiceBusy = true;
		try {
			const res = await fetch('/api/billing/request-invoice', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
				body: JSON.stringify({
					product_id: invoiceProduct.id,
					currency: invoiceCurrency,
					contact: invoiceContact,
					comment: invoiceComment
				})
			});
			const data = await res.json();
			if (!res.ok) {
				invoiceError = data.detail || L.invoiceFail;
				return;
			}
			invoiceSuccess = data.message || L.invoiceSent;
			trackEvent('invoice_submit', {
				plan: invoiceProduct.title || invoiceProduct.name || invoiceProduct.id,
				currency: invoiceCurrency,
				amount: invoiceCurrency === 'KZT' ? invoiceProduct.price_kzt : invoiceProduct.price_uzs
			});
		} catch (e) {
			invoiceError = L.networkErr;
		} finally {
			invoiceBusy = false;
		}
	}

	async function openStarsInvoice(p: any) {
		trackEvent('stars_click', { plan: p.title || p.name || p.id, stars: p.stars });
		const token = await getToken();
		if (!token) {
			payError = L.starsLogin;
			return;
		}
		payBusy = p.id;
		try {
			const res = await fetch('/api/billing/invoice', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
				body: JSON.stringify({ product_id: p.id })
			});
			const data = await res.json();
			if (data.invoice_link) {
				window.open(data.invoice_link, '_blank');
			} else {
				window.open('https://t.me/VyudPublisherBot?start=buy_' + p.id, '_blank');
			}
		} catch (e) {
			window.open('https://t.me/VyudPublisherBot?start=buy_' + p.id, '_blank');
		} finally {
			payBusy = '';
		}
	}

	async function copyLink() {
		try {
			await navigator.clipboard.writeText(deepLink);
			pageNotice = L.linkCopied;
		} catch (e) {
			pageNotice = L.linkCopyFail;
		}
	}
</script>



<svelte:head>
	<title>{L.title} — VYUD Publisher</title>
</svelte:head>

<div class="min-h-screen bg-gray-950 py-12 px-4 sm:px-6 lg:px-8">
	<div class="max-w-6xl mx-auto">
		<div class="mb-10 text-center">
			<h1 class="text-3xl font-bold text-white mb-2">💎 {L.title}</h1>
			<p class="text-gray-400">{L.subtitle}</p>
		</div>

		{#if pageNotice}
			<div class="mb-6 p-4 bg-green-900/30 border border-green-700 rounded-xl text-green-300 text-sm text-center">
				{pageNotice}
				<button class="ml-3 underline" on:click={() => (pageNotice = '')}>{L.close}</button>
			</div>
		{/if}
		{#if payError}
			<div class="mb-6 p-4 bg-red-900/30 border border-red-700 rounded-xl text-red-300 text-sm text-center">
				{payError}
				<button class="ml-3 underline" on:click={() => (payError = '')}>{L.close}</button>
			</div>
		{/if}

		<!-- Current tier + limits -->
		{#if !loadingQuota && quota}
			<div class="mb-10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
				<div class="bg-gray-900 border border-gray-800 rounded-xl p-6">
					<div class="text-sm text-gray-500 mb-1">{L.currentTier}</div>
					<div class="text-2xl font-bold text-white">{TIER_NAMES[quota.tier] || quota.tier}</div>
					{#if subscription && subscription.active}
						<div class="text-sm text-green-400 mt-1">{L.activeUntil} {(subscription.period_end || '').split('T')[0]}</div>
					{/if}
				</div>
				<div class="bg-gray-900 border border-gray-800 rounded-xl p-6">
					<div class="text-sm text-gray-500 mb-1">{L.textsMo}</div>
					<div class="flex items-baseline gap-2">
						<span class="text-2xl font-bold text-white">{quotaDisplay(quota.texts).remaining}</span>
						<span class="text-sm text-gray-500">/ {quota.texts.limit === -1 ? '∞' : quota.texts.limit}</span>
					</div>
					{#if quota.texts.extra > 0}
						<div class="text-xs text-green-400 mt-1">+{quota.texts.extra} {L.credits}</div>
					{/if}
				</div>
				<div class="bg-gray-900 border border-gray-800 rounded-xl p-6">
					<div class="text-sm text-gray-500 mb-1">{L.plansMo}</div>
					<div class="flex items-baseline gap-2">
						<span class="text-2xl font-bold text-white">{quota.content_plans && quota.content_plans.remaining === -1 ? '∞' : quota.content_plans ? quota.content_plans.remaining : '—'}</span>
						<span class="text-sm text-gray-500">{quota.content_plans && quota.content_plans.limit !== -1 ? '/ ' + quota.content_plans.limit : ''}</span>
					</div>
					{#if quota.content_plans && quota.content_plans.extra_plan_credits > 0}
						<div class="text-xs text-green-400 mt-1">+{quota.content_plans.extra_plan_credits} {L.credits}</div>
					{/if}
				</div>
				{#if quota.images && quota.images.limit !== 0}
					<div class="bg-gray-900 border border-gray-800 rounded-xl p-6">
						<div class="text-sm text-gray-500 mb-1">{L.imagesMo}</div>
						<div class="flex items-baseline gap-2">
							<span class="text-2xl font-bold text-white">{quotaDisplay(quota.images).remaining}</span>
							<span class="text-sm text-gray-500">/ {quota.images.limit === -1 ? '∞' : quota.images.limit}</span>
						</div>
					</div>
				{/if}
				<div class="bg-gray-900 border border-gray-800 rounded-xl p-6">
				<div class="text-sm text-gray-500 mb-1">{L.channels}</div>
				<div class="flex items-baseline gap-2">
					<span class="text-2xl font-bold text-white">{quota.channels.used || 0}</span>
					<span class="text-sm text-gray-500">/ {quota.channels.limit === -1 ? '∞' : quota.channels.limit}</span>
				</div>
			</div>
		</div>
		{:else if loadingQuota}
			<div class="mb-10 text-center text-gray-500">{L.loadingQuotas}</div>
		{:else if quotaError}
			<div class="mb-10 p-4 bg-yellow-900/20 border border-yellow-800 rounded-xl text-yellow-300 text-sm text-center">
				{quotaError}
			</div>
		{/if}

		<!-- Telegram binding for notifications + Stars -->
		{#if quota && !(subscription && subscription.active)}
			<div class="mb-10 p-6 bg-blue-950/40 rounded-xl border border-blue-900">
				<h3 class="font-semibold text-blue-200 mb-2">{L.tgBindTitle}</h3>
				<p class="text-blue-300 mb-4 text-sm">
					{L.connectBot} <a href="https://t.me/VyudPublisherBot" target="_blank" class="underline">@VyudPublisherBot</a> —
					{L.tgBindBody}
				</p>
				<div class="flex flex-col sm:flex-row gap-3">
					<button on:click={copyLink} class="flex-1 bg-blue-600 text-white py-3 px-6 rounded-lg hover:bg-blue-500 transition-colors font-medium">
						{L.copyInvite}
					</button>
					<a href={deepLink} target="_blank" class="flex-1 bg-blue-950 text-blue-200 py-3 px-6 rounded-lg text-center hover:bg-blue-900 transition-colors font-medium border border-blue-900">
						{L.openBot}
					</a>
				</div>
			</div>
		{/if}

		{#if loadingProducts}
			<div class="text-center text-gray-500 py-10">{L.loadingPlans}</div>
		{:else}
			<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
				{#each products as product (product.id)}
					<div class="bg-gray-900 border border-gray-800 rounded-xl p-6 hover:border-violet-700 transition-colors flex flex-col relative">
						{#if product.popular}
							<span class="absolute -top-3 left-1/2 -translate-x-1/2 text-[10px] uppercase tracking-widest px-3 py-1 rounded-full bg-violet-600 text-white font-semibold">{L.popular}</span>
						{/if}
						<h3 class="text-lg font-bold mb-1 text-white">{product.title}</h3>
						<div class="text-2xl font-bold text-violet-400 mb-1">
							{product.is_subscription ? fiatPrice(product, 'USD') + L.perMonth : fiatPrice(product, 'USD')}
						</div>
						<div class="text-xs text-gray-500 mb-4">
							≈ {fiatPrice(product, 'KZT')} · {fiatPrice(product, 'UZS')} · {product.stars} ⭐{product.is_subscription ? L.perMo : ''}
						</div>
						<div class="mt-auto flex flex-col gap-2">
							<button
								on:click={() => openInvoiceModal(product)}
								class="w-full py-2.5 rounded-lg font-semibold transition-colors bg-violet-600 text-white hover:bg-violet-500 disabled:opacity-60"
							>
								{L.bankBtn}
							</button>
							<button
								disabled={payBusy === product.id}
								on:click={() => openStarsInvoice(product)}
								class="w-full py-2.5 rounded-lg font-medium transition-colors bg-blue-950 text-blue-200 hover:bg-blue-900 border border-blue-900 disabled:opacity-60"
							>
								⭐ Telegram Stars ({product.stars} ⭐{product.is_subscription ? L.perMo : ''})
							</button>
						</div>
					</div>
				{/each}
			</div>
		{/if}

		<div class="mt-12 grid grid-cols-1 md:grid-cols-3 gap-6">
			<div class="bg-gray-900 border border-gray-800 rounded-xl p-6 text-center">
				<div class="text-4xl mb-3">⚡</div>
				<h3 class="text-lg font-semibold mb-2 text-white">{L.instantTitle}</h3>
				<p class="text-gray-400 text-sm">{L.instantBody}</p>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-xl p-6 text-center">
				<div class="text-4xl mb-3">🏦</div>
				<h3 class="text-lg font-semibold mb-2 text-white">{L.localPayTitle}</h3>
				<p class="text-gray-400 text-sm">{L.localPayBody}</p>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-xl p-6 text-center">
				<div class="text-4xl mb-3">🔄</div>
				<h3 class="text-lg font-semibold mb-2 text-white">{L.autoRenewTitle}</h3>
				<p class="text-gray-400 text-sm">{L.autoRenewBody}</p>
			</div>
		</div>
	</div>
</div>

{#if invoiceProduct}
	<!-- Invoice request modal -->
	<div class="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4" role="presentation" on:click|self={closeInvoiceModal}>
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 w-full max-w-md">
			<h3 class="text-lg font-bold text-white mb-1">{L.invoiceTitle}</h3>
			<p class="text-sm text-gray-400 mb-4">
				{invoiceProduct.title} — {L.invoiceIntro}
			</p>

			{#if invoiceSuccess}
				<div class="p-4 bg-green-900/30 border border-green-700 rounded-xl text-green-300 text-sm mb-4">
					✅ {invoiceSuccess}
				</div>
				<button on:click={closeInvoiceModal} class="w-full bg-gray-800 hover:bg-gray-700 text-gray-200 py-2.5 rounded-lg font-medium border border-gray-700">
					{L.closeCap}
				</button>
			{:else}
				<div class="flex flex-col gap-3">
					<div class="flex flex-col gap-1">
						<label class="text-sm text-gray-400" for="inv-currency">{L.currency}</label>
						<select
							id="inv-currency"
							bind:value={invoiceCurrency}
							class="bg-gray-800 text-gray-100 rounded-xl px-4 py-2.5 text-sm border border-gray-700"
						>
							<option value="KZT">{L.optKzt}</option>
							<option value="UZS">{L.optUzs}</option>
							<option value="USD">{L.optUsd}</option>
						</select>
					</div>
					<div class="flex flex-col gap-1">
						<label class="text-sm text-gray-400" for="inv-contact">{L.contact}</label>
						<input
							id="inv-contact"
							bind:value={invoiceContact}
							class="bg-gray-50 text-gray-900 rounded-xl px-4 py-2.5 text-sm"
							placeholder={L.contactPh}
						/>
					</div>
					<div class="flex flex-col gap-1">
						<label class="text-sm text-gray-400" for="inv-comment">{L.comment}</label>
						<input
							id="inv-comment"
							bind:value={invoiceComment}
							class="bg-gray-50 text-gray-900 rounded-xl px-4 py-2.5 text-sm"
							placeholder={L.commentPh}
						/>
					</div>
					<div class="text-sm text-gray-400">
						{L.amount}: <span class="text-white font-semibold">{fiatPrice(invoiceProduct, invoiceCurrency)}</span>
					</div>
					{#if invoiceError}
						<div class="p-3 bg-red-900/40 border border-red-700 rounded-xl text-red-300 text-sm">{invoiceError}</div>
					{/if}
					<button
						disabled={invoiceBusy}
						on:click={submitInvoice}
						class="bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors"
					>
						{invoiceBusy ? L.sending : L.submitRequest}
					</button>
					<button on:click={closeInvoiceModal} class="text-gray-500 hover:text-gray-300 text-sm">{L.cancel}</button>
				</div>
			{/if}
		</div>
	</div>
{/if}

<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { lang } from '$lib/i18n';
	import InteractiveDemo from '$lib/InteractiveDemo.svelte';
	import { trackEvent } from '$lib/analytics';

	function botClick() {
		trackEvent('tg_bot_click', { location: 'landing' });
	}


	interface Product {
		id: string;
		title: string;
		is_subscription: boolean;
		price_usd_cents: number;
		price_kzt: number;
		price_uzs: number;
		stars: number;
	}

	const FALLBACK: Record<string, Product> = {
		sub_pro: { id: 'sub_pro', title: 'Expert / Pro', is_subscription: true, price_usd_cents: 1900, price_kzt: 9900, price_uzs: 240000, stars: 500 },
		sub_business: { id: 'sub_business', title: 'Business', is_subscription: true, price_usd_cents: 4900, price_kzt: 24900, price_uzs: 620000, stars: 1500 },
		pack_plan_30: { id: 'pack_plan_30', title: 'Quick Start Pack', is_subscription: false, price_usd_cents: 900, price_kzt: 4700, price_uzs: 115000, stars: 200 }
	};

	let authed = false;
	let catalog: Record<string, Product> = { ...FALLBACK };
	let catalogLoaded = false;
	let faqOpen: number | null = 0;

	$: t = $lang === 'ru' ? T_RU : T_EN;

	const MODELS_LIST = ['GPT-4o', 'Claude 3.5 Sonnet', 'Gemini Flash', 'Llama 3.3', 'Qwen Max', 'DeepSeek V3', 'Mistral Large', 'Grok 2', 'Command R+', 'Phi-4', 'Yi-Lightning'];
	const SOON = ['Threads', 'Reels', 'Dzen', 'VK', 'OK'];

	function usd(p: Product) { return p.price_usd_cents / 100; }

	onMount(async () => {
		authed = !!localStorage.getItem('access_token');
		try {
			const res = await fetch('/api/billing/web/catalog');
			if (res.ok) {
				const data = await res.json();
				const products: Product[] = data.products || [];
				if (products.length) {
					const map: Record<string, Product> = {};
					for (const p of products) map[p.id] = p;
					catalog = { ...FALLBACK, ...map };
				}
			}
		} catch (e) {
			console.error('catalog fallback', e);
		} finally {
			catalogLoaded = true;
		}
	});
	const T_RU = {
		heroBadge: '400+ LLM · Автопостинг · MCP-готово',
		h1: 'AI-фабрика контента, которая пишет в вашем стиле и публикует по расписанию',
		sub: 'Соберите контент-план на месяц, прогоните черновики через 400+ моделей OpenRouter (GPT-4o, Claude, Gemini, Llama) и поставьте публикации в Telegram, LinkedIn и Instagram за 10 минут.',
		ctaPrimary: 'Попробовать бесплатно',
		ctaTelegram: 'Открыть в Telegram',
		trust: 'Без привязки карты · 1 канал, 1 контент-план и 7 AI-постов бесплатно',
		openWorkspace: 'Открыть кабинет',
		login: 'Войти', startFree: 'Начать бесплатно',
		navDemo: 'Демо', navModels: 'Модели', navChannels: 'Площадки', navPricing: 'Тарифы',
		liveNow: 'Работает сейчас', soon: 'Скоро в релизе',
		chTelegram: 'Telegram · каналы, уведомления и оплата через @VyudPublisherBot',
		chLinkedIn: 'LinkedIn · личные профили и страницы компаний',
		chInstagram: 'Instagram · автопостинг и подготовка публикаций',
		bentoTitle: 'Возможности', bentoSub: 'Всё, что нужно для системного контента — в одном окне',
		b1: '400+ LLM в одном окне', b1sub: 'OpenRouter даёт 400+ моделей — переключайтесь под задачу без VPN и подписок.',
		b2: 'Human-in-the-loop', b2sub: 'Черновик → правка за 5 минут → очередь. Ваш стиль и стоп-слова сохраняются — без «запаха нейросети».',
		b3: 'Календарь и автопостинг 24/7', b3sub: 'Визуальная сетка, пиковые слоты, автоматическая публикация по расписанию.',
		b4: 'MCP & API-ready', b4sub: 'Нативная совместимость с AI-агентами (Cline, Cursor, Claude) через vyud-publisher-mcp — контент-фабрика по одной команде.',
		b5: 'Оплата без барьеров', b5sub: 'Переводы Kaspi / Payme / Click, KG / TJ и Telegram Stars в 2 тапа.',
		models: 'GPT-4o · Claude · Gemini · Llama · DeepSeek · ещё 400+ через OpenRouter',
		pricingTitle: 'Тарифы', pricingSub: 'Начните бесплатно, растите тогда, когда станет тесно',
		popular: 'Популярный',
		take: 'Взять пакет', choosePro: 'Выбрать Pro', chooseBiz: 'Выбрать Business', startFree2: 'Начать бесплатно',
		month: '/мес', oneTime: 'разово',
		freeTitle: 'Free', freeFeatures: '1 канал · 1 контент-план · 7 AI-постов',
		packTitle: 'Quick Start Pack', packFeatures: 'Контент-план на месяц + 30 AI-постов',
		proTitle: 'Expert / Pro', proFeatures: '5 каналов · 300 AI-постов/мес · все 400+ моделей',
		bizTitle: 'Business', bizFeatures: 'До 20 каналов · для команд и агентств',
		payLine: 'Kaspi · Payme · Click · KG / TJ · Telegram Stars',
		faqTitle: 'Частые вопросы',
		finalTitle: 'Запустите свою AI-фабрику контента сегодня',
		finalSub: 'Бесплатный план без карты. Полный месяц контента — за один вечер.',
		footerEco: 'Экосистема vyud.tech',
		faq: [
			{ q: 'Тексты не будут пахнуть «нейросетью»?', a: 'Нет. VYUD работает по схеме Human-in-the-loop: AI готовит черновик в вашем Tone of Voice, а вы правите за 5 минут перед публикацией. Ваш стиль, стоп-слова и личные формулировки сохраняются — публикуется только то, что вы одобрили.' },
			{ q: 'Какие площадки можно подключить?', a: 'Сейчас работают Telegram (каналы, уведомления и оплата через @VyudPublisherBot), LinkedIn (личные профили и страницы компаний) и Instagram (автопостинг и подготовка публикаций). Threads, Reels, Дзен, VK и OK — в ближайших релизах.' },
			{ q: 'Как платить из Казахстана или Узбекистана?', a: 'Мы поддерживаем локальные способы оплаты: Kaspi (KZT), Payme и Click (UZS), а также переводы из Кыргызстана и Таджикистана в USD и Telegram Stars. Счёт и перевод — в 2 тапа прямо в боте.' },
			{ q: 'Можно ли попробовать бесплатно, без карты?', a: 'Да. Бесплатный план не требует привязки карты: 1 канал, 1 контент-план и 7 AI-постов. Этого достаточно, чтобы собрать первый месяц контента и оценить качество генерации.' },
			{ q: 'Чем Quick Start Pack отличается от подписки?', a: 'Quick Start Pack ($9) — разовый пакет: контент-план на месяц + 30 AI-постов, без автосписаний. Подписка Expert / Pro ($19/мес) даёт 5 каналов, 300 AI-постов в месяц и доступ ко всем 400+ моделям OpenRouter на постоянной основе.' }
		]
	};
	const T_EN = {
		heroBadge: '400+ LLM · Multi-Channel Auto-Publishing · MCP Ready',
		h1: 'The AI Content Engine That Writes in Your Voice and Publishes on Schedule',
		sub: 'Generate a monthly content plan, draft with 400+ OpenRouter models (GPT-4o, Claude, Gemini, Llama), and auto-publish to Telegram, LinkedIn, and Instagram in 10 minutes.',
		ctaPrimary: 'Start Free',
		ctaTelegram: 'Open in Telegram',
		trust: 'No credit card required · 1 channel, 1 content plan & 7 AI posts free',
		openWorkspace: 'Open Workspace',
		login: 'Log in', startFree: 'Start Free',
		navDemo: 'Live Demo', navModels: 'Models', navChannels: 'Channels', navPricing: 'Pricing',
		liveNow: 'Live now', soon: 'Coming soon',
		chTelegram: 'Telegram · channels, notifications & payments via @VyudPublisherBot',
		chLinkedIn: 'LinkedIn · personal profiles and company pages',
		chInstagram: 'Instagram · auto-publishing and post preparation',
		bentoTitle: 'Capabilities', bentoSub: 'Everything you need for systematic content — in one window',
		b1: '400+ LLMs in one window', b1sub: 'OpenRouter brings 400+ models — switch per task, no VPNs or subscriptions.',
		b2: 'Human-in-the-loop', b2sub: 'Draft → 5-minute edit → queue. Your voice and stop-words are preserved — no "AI smell".',
		b3: 'Calendar & 24/7 auto-publishing', b3sub: 'Visual grid, peak slots, automatic scheduled publishing.',
		b4: 'MCP & API-ready', b4sub: 'Native compatibility with AI agents (Cline, Cursor, Claude) via vyud-publisher-mcp — a content factory in one command.',
		b5: 'Frictionless payments', b5sub: 'Bank transfers Kaspi / Payme / Click, KG / TJ and Telegram Stars in two taps.',
		models: 'GPT-4o · Claude · Gemini · Llama · DeepSeek · 400+ more via OpenRouter',
		pricingTitle: 'Pricing', pricingSub: 'Start free, upgrade when you outgrow it',
		popular: 'Popular',
		take: 'Get the pack', choosePro: 'Choose Pro', chooseBiz: 'Choose Business', startFree2: 'Start Free',
		month: '/mo', oneTime: 'one-time',
		freeTitle: 'Free', freeFeatures: '1 channel · 1 content plan · 7 AI posts',
		packTitle: 'Quick Start Pack', packFeatures: 'Monthly content plan + 30 AI posts',
		proTitle: 'Expert / Pro', proFeatures: '5 channels · 300 AI posts/mo · all 400+ models',
		bizTitle: 'Business', bizFeatures: 'Up to 20 channels · for teams and agencies',
		payLine: 'Kaspi · Payme · Click · KG / TJ · Telegram Stars',
		faqTitle: 'FAQ',
		finalTitle: 'Launch your AI content factory today',
		finalSub: 'Free plan, no card. A full month of content — in one evening.',
		footerEco: 'vyud.tech ecosystem',
		faq: [
			{ q: 'Will the texts smell like AI?', a: 'No. VYUD runs a Human-in-the-loop flow: AI prepares drafts in your tone of voice, you spend 5 minutes editing before publishing. Your style, stop-words and personal phrasing are preserved — only what you approve goes live.' },
			{ q: 'Which channels can I connect?', a: 'Telegram (channels, notifications and payments via @VyudPublisherBot), LinkedIn (personal profiles and company pages) and Instagram (auto-publishing and post preparation) are live today. Threads, Reels, Dzen, VK and OK are shipping soon.' },
			{ q: 'How do I pay from Kazakhstan or Uzbekistan?', a: 'We support local methods: Kaspi (KZT), Payme and Click (UZS), plus KG / TJ transfers in USD and Telegram Stars. Payment takes two taps right in the bot.' },
			{ q: 'Can I try it for free without a card?', a: 'Yes. The free plan requires no credit card: 1 channel, 1 content plan and 7 AI posts — enough to build your first month of content and judge generation quality.' },
			{ q: 'Quick Start Pack vs subscription?', a: 'Quick Start Pack ($9) is a one-time pack: a monthly content plan + 30 AI posts, no auto-charges. The Expert / Pro subscription ($19/mo) gives 5 channels, 300 AI posts per month and access to all 400+ OpenRouter models on a rolling basis.' }
		]
	};
</script>

<svelte:head>
	<title>VYUD Publisher — AI Content Engine for Telegram, LinkedIn & Instagram</title>
	<meta name="description" content="Generate a monthly content plan with 400+ frontier LLMs via OpenRouter and auto-publish to Telegram, LinkedIn and Instagram. Free plan, no credit card." />
</svelte:head>
<div class="relative min-h-screen text-gray-100 landing-bg">
	<!-- Sticky header -->
	<header class="sticky top-0 z-50 border-b border-white/[0.08] bg-[#09090B]/80 backdrop-blur-md">
		<div class="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between gap-4">
			<a href="/" class="flex items-center gap-2.5 shrink-0">
				<img src="/logo-mark.svg" alt="VYUD" class="w-8 h-8" />
				<span class="font-display font-bold text-lg tracking-tight leading-none">
					<span class="text-white">VYUD</span><span class="text-[#0D7EFF]"> Publisher</span>
				</span>
				<span class="font-mono text-[10px] px-1.5 py-0.5 rounded border border-[#0D7EFF]/40 text-[#4DA3FF] bg-[#0D7EFF]/10">AI</span>
			</a>
			<nav class="hidden md:flex items-center gap-6 text-sm text-gray-400">
				<a href="#demo" class="hover:text-white transition-colors">{t.navDemo}</a>
				<a href="#models" class="hover:text-white transition-colors">{t.navModels}</a>
				<a href="#channels" class="hover:text-white transition-colors">{t.navChannels}</a>
				<a href="#pricing" class="hover:text-white transition-colors">{t.navPricing}</a>
			</nav>
			<div class="flex items-center gap-2">
				<button
					on:click={() => lang.update((l) => (l === 'ru' ? 'en' : 'ru'))}
					class="font-mono text-xs px-2.5 py-1.5 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.07] text-gray-300 hover:text-white transition-colors"
				>{$lang === 'ru' ? 'EN' : 'RU'}</button>
				{#if authed}
					<a href="/calendar" class="text-sm font-semibold text-white px-4 py-1.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">{t.openWorkspace}</a>
				{:else}
					<a href="/login" class="hidden sm:block text-sm text-gray-300 hover:text-white px-3 py-1.5 transition-colors">{t.login}</a>
					<a href="/register" class="text-sm font-semibold text-white px-4 py-1.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">{t.startFree}</a>
				{/if}
			</div>
		</div>
	</header>

	<!-- Hero -->
	<section class="relative w-full px-4 pt-20 pb-24">
		<div class="max-w-5xl mx-auto text-center">
			<span class="inline-block font-mono text-xs px-3 py-1.5 rounded-full border border-white/10 bg-white/[0.04] text-gray-300 mb-8">
				<span class="text-[#4DA3FF]">◆</span> {t.heroBadge}
			</span>
			<h1 class="text-4xl md:text-6xl font-bold text-white tracking-tight leading-[1.08] mb-6">{t.h1}</h1>
			<p class="text-base md:text-lg text-gray-400 max-w-3xl mx-auto mb-10 leading-relaxed">{t.sub}</p>
			<div class="flex flex-col sm:flex-row items-center justify-center gap-4 mb-6">
				<a
					href="/register"
					class="w-full sm:w-auto text-base font-semibold text-white px-7 py-3.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors shadow-[0_0_30px_rgba(13,126,255,0.25)]"
				>{t.ctaPrimary} →</a>
				<a
					on:click={botClick}
					href="https://t.me/VyudPublisherBot"
					target="_blank"
					rel="noopener noreferrer"
					class="w-full sm:w-auto inline-flex items-center justify-center gap-2 text-base font-semibold text-gray-200 px-7 py-3.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] hover:border-white/25 transition-colors"
				>
					<svg class="w-5 h-5 text-[#29A9EB]" viewBox="0 0 24 24" fill="currentColor"><path d="M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z"/></svg>
					{t.ctaTelegram}
				</a>
			</div>
			<p class="font-mono text-xs text-gray-500">{t.trust}</p>
		</div>
	</section>
	<InteractiveDemo />

	<!-- Channels -->
	<section id="channels" class="w-full py-24 px-4 border-t border-white/[0.06]">
		<div class="max-w-6xl mx-auto">
			<div class="text-center mb-12">
				<h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight mb-3">{t.liveNow}</h2>
				<p class="font-mono text-xs text-gray-500 uppercase tracking-widest">Telegram · LinkedIn · Instagram</p>
			</div>
			<div class="grid grid-cols-1 md:grid-cols-3 gap-5 mb-10">
				<div class="group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors">
					<div class="flex items-center justify-between mb-4">
						<span class="w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl">✈️</span>
						<span class="inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>Live</span>
					</div>
					<p class="text-white font-semibold mb-1">Telegram</p>
					<p class="text-xs text-gray-400 leading-relaxed">{t.chTelegram}</p>
				</div>
				<div class="group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors">
					<div class="flex items-center justify-between mb-4">
						<span class="w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl">💼</span>
						<span class="inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>Live</span>
					</div>
					<p class="text-white font-semibold mb-1">LinkedIn</p>
					<p class="text-xs text-gray-400 leading-relaxed">{t.chLinkedIn}</p>
				</div>
				<div class="group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors">
					<div class="flex items-center justify-between mb-4">
						<span class="w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl">📸</span>
						<span class="inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>Live</span>
					</div>
					<p class="text-white font-semibold mb-1">Instagram</p>
					<p class="text-xs text-gray-400 leading-relaxed">{t.chInstagram}</p>
				</div>
			</div>
			<div class="flex flex-wrap items-center justify-center gap-3">
				<span class="font-mono text-xs text-gray-500 uppercase tracking-wider mr-2">{t.soon}:</span>
				{#each SOON as s}
					<span class="font-mono text-xs px-3 py-1.5 rounded-full border border-white/10 bg-white/[0.03] text-gray-400">{s === 'Dzen' ? ($lang === 'ru' ? 'Дзен' : 'Dzen') : s} <span class="text-[#4DA3FF]/70">· {t.soon}</span></span>
				{/each}
			</div>
		</div>
	</section>
	<!-- Bento grid -->
	<section id="models" class="w-full py-24 px-4 border-t border-white/[0.06]">
		<div class="max-w-6xl mx-auto">
			<div class="text-center mb-12">
				<p class="font-mono text-xs text-[#0D7EFF] mb-3 tracking-widest uppercase">{t.bentoTitle}</p>
				<h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight">{t.bentoSub}</h2>
			</div>
			<div class="grid grid-cols-1 md:grid-cols-6 gap-5">
				<div class="md:col-span-4 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors">
					<p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest">01 · Multi-LLM</p>
					<p class="text-lg font-semibold text-white mb-1">{t.b1}</p>
					<p class="text-sm text-gray-400 mb-4">{t.b1sub}</p>
					<div class="flex flex-wrap gap-2">
						{#each MODELS_LIST as m}
							<span class="font-mono text-[10px] px-2 py-1 rounded border border-white/10 bg-[#09090B] text-gray-300">{m}</span>
						{/each}
					</div>
				</div>
				<div class="md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors">
					<p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest">02 · HITL</p>
					<p class="text-lg font-semibold text-white mb-1">{t.b2}</p>
					<p class="text-sm text-gray-400">{t.b2sub}</p>
					<p class="font-mono text-[10px] text-gray-500 mt-4">Draft → Edit 5min → Queue ✓</p>
				</div>
				<div class="md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors">
					<p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest">03 · Calendar</p>
					<p class="text-lg font-semibold text-white mb-1">{t.b3}</p>
					<p class="text-sm text-gray-400">{t.b3sub}</p>
					<div class="mt-4 grid grid-cols-7 gap-1">
						{#each Array(14) as _, i}
							<span class="h-4 rounded-sm {i % 5 === 2 ? 'bg-[#0D7EFF]/70' : i % 3 === 1 ? 'bg-[#0D7EFF]/25' : 'bg-white/[0.06]'}"></span>
						{/each}
					</div>
				</div>
				<div class="md:col-span-2 rounded-xl border border-[#0D7EFF]/30 bg-gradient-to-b from-[#0D7EFF]/10 to-[#111114] p-6 hover:border-[#0D7EFF]/60 transition-colors">
					<p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest">04 · MCP</p>
					<p class="text-lg font-semibold text-white mb-1">{t.b4}</p>
					<p class="text-sm text-gray-400">{t.b4sub}</p>
					<p class="font-mono text-[10px] text-[#4DA3FF] mt-4">$ vyud-publisher-mcp → publish</p>
				</div>
				<div class="md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors">
					<p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest">05 · Payments</p>
					<p class="text-lg font-semibold text-white mb-1">{t.b5}</p>
					<p class="text-sm text-gray-400">{t.b5sub}</p>
					<p class="font-mono text-[10px] text-gray-500 mt-4">₸ · so'm · $ · ⭐</p>
				</div>
			</div>
			<p class="font-mono text-xs text-gray-500 text-center mt-8">{t.models}</p>
		</div>
	</section>
	<!-- Pricing -->
	<section id="pricing" class="w-full py-24 px-4 border-t border-white/[0.06]">
		<div class="max-w-6xl mx-auto">
			<div class="text-center mb-14">
				<h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight mb-3">{t.pricingTitle}</h2>
				<p class="text-base text-gray-400">{t.pricingSub}</p>
			</div>
			<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 items-stretch">
				<!-- Free -->
				<div class="rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors">
					<p class="font-mono text-xs text-gray-500 mb-3">{t.freeTitle}</p>
					<p class="text-3xl font-bold text-white mb-1">$0</p>
					<p class="font-mono text-[10px] text-gray-600 mb-5">free forever</p>
					<p class="text-sm text-gray-400 mb-6 flex-1">{t.freeFeatures}</p>
					<a href="/register" class="block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors">{t.startFree2}</a>
				</div>
				<!-- Quick Start Pack -->
				<div class="rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors">
					<p class="font-mono text-xs text-gray-500 mb-3">{t.packTitle}</p>
					<p class="text-3xl font-bold text-white mb-1">${catalogLoaded && catalog['pack_plan_30'] ? usd(catalog['pack_plan_30']) : 9}</p>
					<p class="font-mono text-[10px] text-gray-600 mb-5">{t.oneTime}{catalogLoaded && catalog['pack_plan_30'] ? ` · ${catalog['pack_plan_30'].price_kzt.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} ₸ · ${catalog['pack_plan_30'].price_uzs.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} so'm · ${catalog['pack_plan_30'].stars} ⭐` : ' · 4 700 ₸ · 115 000 so\'m · 200 ⭐'}</p>
					<p class="text-sm text-gray-400 mb-6 flex-1">{t.packFeatures}</p>
					<a href="/register" class="block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors">{t.take}</a>
				</div>
				<!-- Expert / Pro -->
				<div class="relative rounded-xl border border-[#0D7EFF]/50 bg-gradient-to-b from-[#0D7EFF]/15 to-[#111114] p-6 flex flex-col shadow-[0_0_40px_rgba(13,126,255,0.15)]">
					<span class="absolute -top-3 left-1/2 -translate-x-1/2 font-mono text-[10px] px-3 py-1 rounded-full bg-[#0D7EFF] text-white">{t.popular}</span>
					<p class="font-mono text-xs text-[#4DA3FF] mb-3">{t.proTitle}</p>
					<p class="text-3xl font-bold text-white mb-1">${catalogLoaded && catalog['sub_pro'] ? usd(catalog['sub_pro']) : 19}<span class="text-sm font-normal text-gray-400">{t.month}</span></p>
					<p class="font-mono text-[10px] text-gray-500 mb-5">{catalogLoaded && catalog['sub_pro'] ? `${catalog['sub_pro'].price_kzt.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} ₸ · ${catalog['sub_pro'].price_uzs.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} so'm · ${catalog['sub_pro'].stars} ⭐` : '9 900 ₸ · 240 000 so\'m · 500 ⭐'}</p>
					<p class="text-sm text-gray-300 mb-6 flex-1">{t.proFeatures}</p>
					<a href="/register" class="block text-center text-sm font-semibold text-white px-4 py-2.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">{t.choosePro}</a>
				</div>
				<!-- Business -->
				<div class="rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors">
					<p class="font-mono text-xs text-gray-500 mb-3">{t.bizTitle}</p>
					<p class="text-3xl font-bold text-white mb-1">${catalogLoaded && catalog['sub_business'] ? usd(catalog['sub_business']) : 49}<span class="text-sm font-normal text-gray-400">{t.month}</span></p>
					<p class="font-mono text-[10px] text-gray-600 mb-5">{catalogLoaded && catalog['sub_business'] ? `${catalog['sub_business'].price_kzt.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} ₸ · ${catalog['sub_business'].price_uzs.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} so'm · ${catalog['sub_business'].stars} ⭐` : '24 900 ₸ · 620 000 so\'m · 1500 ⭐'}</p>
					<p class="text-sm text-gray-400 mb-6 flex-1">{t.bizFeatures}</p>
					<a href="/register" class="block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors">{t.chooseBiz}</a>
				</div>
			</div>
			<p class="font-mono text-xs text-gray-500 text-center mt-10">{t.payLine}</p>
		</div>
	</section>
	<!-- FAQ -->
	<section class="w-full py-24 px-4 border-t border-white/[0.06]">
		<div class="max-w-3xl mx-auto">
			<h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight text-center mb-12">{t.faqTitle}</h2>
			<div class="space-y-3">
				{#each t.faq as item, i}
					<div class="rounded-xl border border-white/[0.08] bg-[#111114] overflow-hidden">
						<button
							on:click={() => (faqOpen = faqOpen === i ? null : i)}
							class="w-full flex items-center justify-between gap-4 text-left px-5 py-4 hover:bg-white/[0.02] transition-colors"
						>
							<span class="text-sm md:text-base font-medium text-gray-100">{item.q}</span>
							<span class="font-mono text-[#4DA3FF] shrink-0 transition-transform {faqOpen === i ? 'rotate-45' : ''}">+</span>
						</button>
						{#if faqOpen === i}
							<p class="px-5 pb-5 text-sm text-gray-400 leading-relaxed">{item.a}</p>
						{/if}
					</div>
				{/each}
			</div>
		</div>
	</section>

	<!-- Final CTA -->
	<section class="w-full py-24 px-4 border-t border-white/[0.06]">
		<div class="max-w-4xl mx-auto rounded-2xl border border-[#0D7EFF]/30 bg-gradient-to-b from-[#0D7EFF]/15 to-[#111114] p-10 md:p-14 text-center">
			<h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight mb-4">{t.finalTitle}</h2>
			<p class="text-base text-gray-400 mb-8">{t.finalSub}</p>
			<div class="flex flex-col sm:flex-row items-center justify-center gap-4">
				<a href="/register" class="w-full sm:w-auto text-base font-semibold text-white px-7 py-3.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">{t.ctaPrimary} →</a>
				<a on:click={botClick} href="https://t.me/VyudPublisherBot" target="_blank" rel="noopener noreferrer" class="w-full sm:w-auto inline-flex items-center justify-center gap-2 text-base font-semibold text-gray-200 px-7 py-3.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors">
					<svg class="w-5 h-5 text-[#29A9EB]" viewBox="0 0 24 24" fill="currentColor"><path d="M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z"/></svg>
					{t.ctaTelegram}
				</a>
			</div>
		</div>
	</section>

	<!-- Footer -->
	<footer class="w-full border-t border-white/[0.06] px-4 py-10">
		<div class="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
			<div class="flex items-center gap-2.5">
				<img src="/logo-mark.svg" alt="VYUD" class="w-6 h-6" />
				<span class="font-display font-bold text-sm"><span class="text-white">VYUD</span><span class="text-[#0D7EFF]"> Publisher</span></span>
				<span class="font-mono text-[10px] px-1.5 py-0.5 rounded border border-[#0D7EFF]/40 text-[#4DA3FF] bg-[#0D7EFF]/10">AI</span>
			</div>
			<div class="flex items-center gap-5 text-sm text-gray-500">
				<a on:click={botClick} href="https://t.me/VyudPublisherBot" target="_blank" rel="noopener noreferrer" class="hover:text-gray-300 transition-colors">@VyudPublisherBot</a>
				<a href="https://vyud.tech" target="_blank" rel="noopener noreferrer" class="hover:text-gray-300 transition-colors">{t.footerEco}</a>
				<a href="/login" class="hover:text-gray-300 transition-colors">{t.login}</a>
			</div>
			<button
				on:click={() => lang.update((l) => (l === 'ru' ? 'en' : 'ru'))}
				class="font-mono text-xs px-2.5 py-1.5 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.07] text-gray-300 hover:text-white transition-colors"
			>{$lang === 'ru' ? 'EN' : 'RU'}</button>
		</div>
	</footer>
</div>

<style>
	.landing-bg {
		background-color: #09090b;
		background-image:
			radial-gradient(ellipse 80% 50% at 50% -10%, rgba(13, 126, 255, 0.12), transparent),
			linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
			linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
		background-size: 100% 100%, 64px 64px, 64px 64px;
	}
</style>

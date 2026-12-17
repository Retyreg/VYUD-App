<script lang="ts">
	// Статистика каналов Дзена: GET /api/analytics/dzen/channels.
	// Данные — замеры сборщика collectors/dzen_stats (раз в 3 часа) с публичной
	// страницы канала, поэтому «просмотры» — сумма по карточкам, видимым на
	// странице, а не по всему каналу. Блок не показывается, если Дзен-каналов нет.
	import { onMount } from 'svelte';
	import { apiFetch } from '$lib/api';
	import { lang } from '$lib/i18n';

	type Point = { captured_at: string; subscribers: number | null; views: number | null };
	type Channel = {
		account_id: string;
		name: string | null;
		channel_url: string | null;
		subscribers_end: number | null;
		subscribers_delta: number | null;
		views_end: number | null;
		views_delta: number | null;
		publications_seen: number | null;
		last_capture_at: string | null;
		source: string | null;
		stale: boolean;
		warning?: string;
		points: Point[];
	};

	const PERIODS = [7, 30, 90];
	let L: any;
	$: L = $lang === 'ru'
		? {
			days: (d: number) => `${d} дней`,
			title: 'Дзен', subtitle: 'Подписчики и просмотры с публичной страницы канала · замер раз в 3 часа',
			periodAria: 'Период',
			subscribers: 'Подписчики', views: 'Просмотры', forPeriod: 'за период',
			viewsTitle: 'Сумма просмотров карточек, видимых на странице канала',
			subsAria: (name: string) => `Подписчики канала ${name} за период`,
			subsShort: 'подп.',
			needTwoPoints: 'Для графика нужно хотя бы два замера за период.',
			measured: 'Замер:', cardsOnPage: 'Карточек на странице:',
			byText: 'по тексту страницы', byTextTitle: 'Встроенные данные страницы не нашлись — числа взяты из текста',
			staleOld: 'Нет свежих замеров больше суток', staleNone: 'Замеров ещё нет', staleTail: '— проверь сборщик vyud-dzen-stats.'
		}
		: {
			days: (d: number) => `${d} days`,
			title: 'Dzen', subtitle: 'Subscribers and views from the public channel page · measured every 3 hours',
			periodAria: 'Period',
			subscribers: 'Subscribers', views: 'Views', forPeriod: 'for the period',
			viewsTitle: 'Sum of views of the cards visible on the channel page',
			subsAria: (name: string) => `Subscribers of ${name} for the period`,
			subsShort: 'subs',
			needTwoPoints: 'The chart needs at least two measurements in the period.',
			measured: 'Measured:', cardsOnPage: 'Cards on page:',
			byText: 'from page text', byTextTitle: 'Embedded page data not found — numbers taken from the page text',
			staleOld: 'No fresh measurements for over a day', staleNone: 'No measurements yet', staleTail: '— check the vyud-dzen-stats collector.'
		};

	let days = 7;
	let channels: Channel[] = [];
	let loaded = false;
	let loading = false;
	let error = '';

	async function load() {
		loading = true;
		error = '';
		try {
			const since = new Date(Date.now() - days * 86400_000).toISOString().slice(0, 10);
			const res = await apiFetch(`/api/analytics/dzen/channels?since=${since}`);
			if (!res.ok) {
				// Чаще всего — миграция ещё не применена (502 от PostgREST).
				error = $lang === 'ru' ? 'Статистика Дзена сейчас недоступна' : 'Dzen stats are unavailable right now';
				return;
			}
			channels = (await res.json()).channels ?? [];
		} catch (e: any) {
			error = e?.message || 'Network error';
		} finally {
			loading = false;
			loaded = true;
		}
	}

	function selectPeriod(d: number) {
		if (d === days) return;
		days = d;
		load();
	}

	onMount(load);

	function fmt(n: number | null | undefined): string {
		if (n == null) return '—';
		if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
		if (n >= 10_000) return (n / 1000).toFixed(1) + 'k';
		return n.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US');
	}

	function fmtDelta(n: number | null | undefined): string {
		if (n == null) return '';
		if (n === 0) return '±0';
		return (n > 0 ? '+' : '−') + fmt(Math.abs(n));
	}

	function fmtDate(dt: string | null): string {
		if (!dt) return '—';
		return new Date(dt).toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
	}

	// ── Мини-график подписчиков ───────────────────────────────────────────
	const W = 240;
	const H = 48;
	const PAD = 4;

	function series(points: Point[]): { x: number; y: number; p: Point }[] {
		const pts = points.filter((p) => p.subscribers != null);
		if (pts.length < 2) return [];
		const t0 = new Date(pts[0].captured_at).getTime();
		const t1 = new Date(pts[pts.length - 1].captured_at).getTime();
		const vals = pts.map((p) => p.subscribers as number);
		const lo = Math.min(...vals);
		const hi = Math.max(...vals);
		// Плоский ряд рисуем посередине, а не по нижнему краю.
		const span = hi - lo || 1;
		return pts.map((p) => ({
			x: PAD + ((new Date(p.captured_at).getTime() - t0) / (t1 - t0 || 1)) * (W - 2 * PAD),
			y: hi === lo ? H / 2 : H - PAD - (((p.subscribers as number) - lo) / span) * (H - 2 * PAD),
			p
		}));
	}

	function path(xy: { x: number; y: number }[]): string {
		return xy.map((pt, i) => `${i ? 'L' : 'M'}${pt.x.toFixed(1)},${pt.y.toFixed(1)}`).join(' ');
	}

	// Наведение: ближайшая по X точка конкретного канала.
	let hover: { id: string; i: number } | null = null;

	function onMove(e: MouseEvent, id: string, xy: { x: number }[]) {
		const svg = e.currentTarget as SVGSVGElement;
		const rect = svg.getBoundingClientRect();
		const x = ((e.clientX - rect.left) / rect.width) * W;
		let best = 0;
		for (let i = 1; i < xy.length; i++) {
			if (Math.abs(xy[i].x - x) < Math.abs(xy[best].x - x)) best = i;
		}
		hover = { id, i: best };
	}
</script>

{#if loaded && (channels.length || error)}
	<section class="mb-8">
		<div class="flex items-center justify-between gap-3 mb-3 flex-wrap">
			<div>
				<h2 class="text-lg font-semibold text-gray-100">{L.title}</h2>
				<p class="text-xs text-gray-500">{L.subtitle}</p>
			</div>
			<div class="flex gap-1 bg-gray-800 rounded-xl p-1" role="group" aria-label={L.periodAria}>
				{#each PERIODS as d}
					<button on:click={() => selectPeriod(d)} disabled={loading}
						class="px-3 py-1.5 rounded-lg text-xs font-medium transition-colors disabled:opacity-60 {days === d ? 'bg-gray-700 text-gray-100' : 'text-gray-400 hover:text-gray-200'}"
					>{L.days(d)}</button>
				{/each}
			</div>
		</div>

		{#if error}
			<p class="text-sm text-amber-400 bg-amber-900/20 border border-amber-800 rounded-xl px-4 py-3">{error}</p>
		{:else}
			<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
				{#each channels as ch (ch.account_id)}
					{@const xy = series(ch.points)}
					{@const h = hover && hover.id === ch.account_id ? xy[hover.i] : null}
					<div class="bg-gray-900 border border-gray-800 rounded-2xl p-4 flex flex-col gap-3">
						<div class="flex items-center justify-between gap-2 min-w-0">
							<div class="flex items-center gap-2 min-w-0">
								<span class="text-xs font-bold text-white px-2 py-0.5 rounded bg-neutral-700 shrink-0">dzen</span>
								{#if ch.channel_url}
									<a href={ch.channel_url} target="_blank" rel="noopener noreferrer"
										class="text-sm font-medium text-gray-100 hover:text-violet-300 truncate">{ch.name || ch.channel_url}</a>
								{:else}
									<span class="text-sm font-medium text-gray-100 truncate">{ch.name || '—'}</span>
								{/if}
							</div>
						</div>

						<div class="grid grid-cols-2 gap-3">
							<div>
								<p class="text-xs text-gray-400">{L.subscribers}</p>
								<p class="text-2xl font-bold text-gray-100">{fmt(ch.subscribers_end)}</p>
								{#if ch.subscribers_delta != null}
									<p class="text-xs text-gray-400">{fmtDelta(ch.subscribers_delta)} {L.forPeriod}</p>
								{/if}
							</div>
							<div>
								<p class="text-xs text-gray-400" title={L.viewsTitle}>{L.views}</p>
								<p class="text-2xl font-bold text-gray-100">{fmt(ch.views_end)}</p>
								{#if ch.views_delta != null}
									<p class="text-xs text-gray-400">{fmtDelta(ch.views_delta)} {L.forPeriod}</p>
								{/if}
							</div>
						</div>

						{#if xy.length}
							<div class="relative">
								<svg viewBox="0 0 {W} {H}" class="w-full h-12 cursor-crosshair" preserveAspectRatio="none"
									role="img" aria-label={L.subsAria(ch.name ?? '')}
									on:mousemove={(e) => onMove(e, ch.account_id, xy)} on:mouseleave={() => (hover = null)}>
									<path d={path(xy)} fill="none" stroke="#a78bfa" stroke-width="2"
										stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
									{#if h}
										<line x1={h.x} x2={h.x} y1="0" y2={H} stroke="#4b5563" stroke-width="1" vector-effect="non-scaling-stroke"/>
									{/if}
								</svg>
								{#if h}
									<div class="absolute -top-8 text-xs bg-gray-800 border border-gray-700 text-gray-100 rounded-lg px-2 py-1 whitespace-nowrap pointer-events-none"
										style="left: clamp(0px, calc({(h.x / W) * 100}% - 60px), calc(100% - 120px))">
										{fmtDate(h.p.captured_at)} · {fmt(h.p.subscribers)} {L.subsShort}
									</div>
								{/if}
							</div>
						{:else}
							<p class="text-xs text-gray-500">{L.needTwoPoints}</p>
						{/if}

						<div class="text-xs text-gray-500 flex flex-wrap gap-x-3 gap-y-1">
							<span>{L.measured} {fmtDate(ch.last_capture_at)}</span>
							{#if ch.publications_seen != null}<span>{L.cardsOnPage} {ch.publications_seen}</span>{/if}
							{#if ch.source === 'text'}<span title={L.byTextTitle}>{L.byText}</span>{/if}
						</div>

						{#if ch.stale}
							<p class="text-xs text-amber-400">⚠ {ch.last_capture_at ? L.staleOld : L.staleNone} {L.staleTail}</p>
						{/if}
					</div>
				{/each}
			</div>
		{/if}
	</section>
{/if}

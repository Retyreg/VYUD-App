<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { apiFetch } from '$lib/api';
	import { lang, t } from '$lib/i18n';
	import PostModal from '$lib/PostModal.svelte';

	type Post = {
		id: string;
		content: string;
		platform: string;
		status: string;
		scheduled_at: string | null;
		created_at: string;
		account_id?: string | null;
		image_url?: string | null;
		attachments?: { url: string; filename: string; size?: number }[] | null;
	};
	type Account = { id: string; name: string; platform: string };

	const PLATFORM_COLORS: Record<string, string> = {
		telegram: 'bg-blue-500',
		linkedin: 'bg-blue-700',
		vk: 'bg-blue-400',
		instagram: 'bg-pink-500',
		x: 'bg-gray-900',
		ok: 'bg-orange-500',
		blog: 'bg-emerald-600',
		dzen: 'bg-neutral-700',
	};
	let PLATFORM_LABELS: Record<string, string>;
	$: PLATFORM_LABELS = {
		telegram: 'TG',
		linkedin: 'in',
		vk: 'VK',
		instagram: 'IG',
		x: 'X',
		ok: 'OK',
		blog: $lang === 'ru' ? 'Блог' : 'Blog',
		dzen: $lang === 'ru' ? 'Дзен' : 'Dzen',
	};
	const PLATFORM_ICONS: Record<string, string> = {
		telegram: '✈️',
		linkedin: '💼',
		vk: '🅥',
		instagram: '📸',
		x: '𝕏',
		ok: '🅾️',
		blog: '📝',
		dzen: '🎧',
	};
	// Postiz-style status dots: draft = amber, scheduled = blue, published = green.
	const STATUS_DOT: Record<string, string> = {
		draft: 'bg-amber-400',
		scheduled: 'bg-[#0D7EFF]',
		published: 'bg-emerald-400',
		failed: 'bg-red-500',
		publishing: 'bg-violet-400',
	};

	let posts: Post[] = [];
	let accounts: Account[] = [];
	let loading = true;
	let error = '';
	let selectedPost: Post | null = null;

	// Workspace state
	let view: 'week' | 'month' | 'queue' = 'month';
	let channelFilter = ''; // '' = all channels
	let quota: any = null;
	let quotaLoading = false;

	// Onboarding: thin dismissible strip with X/3 progress.
	let onboardingVisible = false;
	const ONBOARDING_KEY = 'calendar.onboardingDismissed';

	let currentDate = new Date();
	let currentYear = currentDate.getFullYear();
	let currentMonth = currentDate.getMonth();

	const MONTHS_RU = [
		'Январь','Февраль','Март','Апрель','Май','Июнь',
		'Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'
	];
	const MONTHS_EN = [
		'January','February','March','April','May','June',
		'July','August','September','October','November','December'
	];
	const MONTHS_RU_GENITIVE = [
		'января','февраля','марта','апреля','мая','июня',
		'июля','августа','сентября','октября','ноября','декабря'
	];
	const MONTHS_EN_SHORT = [
		'Jan','Feb','Mar','Apr','May','Jun',
		'Jul','Aug','Sep','Oct','Nov','Dec'
	];
	const DAYS_SHORT_RU = ['Пн','Вт','Ср','Чт','Пт','Сб','Вс'];
	const DAYS_SHORT_EN = ['Mo','Tu','We','Th','Fr','Sa','Su'];

	$: MONTHS = $lang === 'ru' ? MONTHS_RU : MONTHS_EN;
	$: DAYS_SHORT = $lang === 'ru' ? DAYS_SHORT_RU : DAYS_SHORT_EN;

	async function loadPosts() {
		loading = true;
		error = '';
		try {
			const res = await apiFetch('/api/posts/');
			if (!res.ok) throw new Error(`HTTP ${res.status}`);
			posts = await res.json();
		} catch (e: any) {
			error = e.message || $t('cal.errorLoad');
		} finally {
			loading = false;
		}
	}

	async function loadAccounts() {
		try {
			const res = await apiFetch('/api/accounts/');
			if (res.ok) accounts = await res.json();
		} catch {
			/* account names are a nicety — ignore failures */
		}
	}

	async function loadQuota() {
		quotaLoading = true;
		try {
			const res = await apiFetch('/api/billing/quota');
			if (res.ok) quota = await res.json();
		} catch {
			/* sidebar quota is a nicety — ignore failures */
		} finally {
			quotaLoading = false;
		}
	}

	function quotaItem(q: any): QuotaItem {
		if (!q) return { used: 0, limit: 0 };
		const used = (q.used_subscription || 0) + (q.used_credits || 0) + (q.used_lead_magnet || 0);
		return { used, limit: q.limit ?? 0, extra: q.extra_credits || 0 };
	}
	function quotaPercent(q: any): number {
		const item = quotaItem(q);
		if (item.limit === -1 || !item.limit) return 0;
		return Math.min(100, Math.round((item.used / item.limit) * 100));
	}

	function initOnboarding() {
		const dismissed = typeof localStorage !== 'undefined' && localStorage.getItem(ONBOARDING_KEY) === '1';
		onboardingVisible = !dismissed && !(accounts.length >= 1 && posts.length >= 1);
	}

	onMount(() => {
		loadPosts();
		loadAccounts();
		loadQuota();
		initOnboarding();
	});

	function dismissOnboarding() {
		onboardingVisible = false;
		if (typeof localStorage !== 'undefined') localStorage.setItem(ONBOARDING_KEY, '1');
	}
	// Re-check once data is loaded (onMount runs before responses arrive).
	$: if (!loading) initOnboarding();

	function getDaysInMonth(year: number, month: number) {
		return new Date(year, month + 1, 0).getDate();
	}

	function getFirstDayOfWeek(year: number, month: number) {
		// 0=Mon...6=Sun
		const d = new Date(year, month, 1).getDay();
		return d === 0 ? 6 : d - 1;
	}

	function getPostsForDay(day: number) {
		return filteredPosts.filter((p) => {
			const dt = p.scheduled_at || p.created_at;
			if (!dt) return false;
			const d = new Date(dt);
			return d.getFullYear() === currentYear && d.getMonth() === currentMonth && d.getDate() === day;
		});
	}

	function isoMonday(d: Date): Date {
		const copy = new Date(d);
		const day = copy.getDay();
		copy.setDate(copy.getDate() - (day === 0 ? 6 : day - 1));
		copy.setHours(0, 0, 0, 0);
		return copy;
	}
	function postsForWeekDay(monday: Date, offset: number): Post[] {
		const target = new Date(monday);
		target.setDate(monday.getDate() + offset);
		return filteredPosts.filter((p) => {
			const dt = p.scheduled_at || p.created_at;
			if (!dt) return false;
			const d = new Date(dt);
			return d.getFullYear() === target.getFullYear() && d.getMonth() === target.getMonth() && d.getDate() === target.getDate();
		});
	}

	$: weekMonday = isoMonday(currentDate);

	function shiftWeek(dir: number) {
		currentDate = new Date(currentDate.getFullYear(), currentDate.getMonth(), currentDate.getDate() + dir * 7);
		currentYear = currentDate.getFullYear();
		currentMonth = currentDate.getMonth();
	}
	function goToday() {
		currentDate = new Date();
		currentYear = currentDate.getFullYear();
		currentMonth = currentDate.getMonth();
	}

	$: calendarDays = (() => {
		const daysInMonth = getDaysInMonth(currentYear, currentMonth);
		const firstDay = getFirstDayOfWeek(currentYear, currentMonth);
		const days: (number | null)[] = Array(firstDay).fill(null);
		for (let i = 1; i <= daysInMonth; i++) days.push(i);
		while (days.length % 7 !== 0) days.push(null);
		return days;
	})();

	// Channel filter: '' = all channels, otherwise account_id.
	$: filteredPosts = channelFilter ? posts.filter((p) => p.account_id === channelFilter) : posts;

	$: scheduledPosts = filteredPosts
		.filter((p) => {
			if (p.status !== 'scheduled' || !p.scheduled_at) return false;
			return new Date(p.scheduled_at) >= new Date();
		})
		.sort((a, b) => new Date(a.scheduled_at!).getTime() - new Date(b.scheduled_at!).getTime());

	// Queue view: everything still waiting to go out, soonest first.
	$: queuePosts = filteredPosts
		.filter((p) => p.status === 'scheduled' || p.status === 'publishing')
		.sort((a, b) => {
			const ta = new Date(a.scheduled_at || a.created_at).getTime();
			const tb = new Date(b.scheduled_at || b.created_at).getTime();
			return ta - tb;
		});

	$: totalPosts = filteredPosts.length;
	$: scheduledCount = scheduledPosts.length;

	// Onboarding progress (X/3): channel connected / first post / something scheduled.
	$: onboardingSteps = [
		accounts.length >= 1,
		posts.length >= 1,
		posts.some((p) => p.status === 'scheduled' || p.status === 'published')
	];
	$: onboardingDoneCount = onboardingSteps.filter(Boolean).length;

	function prevMonth() {
		if (currentMonth === 0) { currentYear--; currentMonth = 11; }
		else currentMonth--;
	}
	function nextMonth() {
		if (currentMonth === 11) { currentYear++; currentMonth = 0; }
		else currentMonth++;
	}

	function isToday(day: number) {
		const now = new Date();
		return now.getFullYear() === currentYear && now.getMonth() === currentMonth && now.getDate() === day;
	}
	function isTodayDate(d: Date) {
		const now = new Date();
		return d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate();
	}

	function formatTime(dt: string) {
		const d = new Date(dt);
		return d.toLocaleTimeString($lang === 'ru' ? 'ru-RU' : 'en-US', { hour: '2-digit', minute: '2-digit' });
	}
	function formatDay(dt: string) {
		const d = new Date(dt);
		if ($lang === 'ru') {
			return `${d.getDate()} ${MONTHS_RU_GENITIVE[d.getMonth()]}, ${formatTime(dt)}`;
		}
		return `${MONTHS_EN_SHORT[d.getMonth()]} ${d.getDate()}, ${formatTime(dt)}`;
	}
	function isoDate(year: number, month: number, day: number): string {
		const m = String(month + 1).padStart(2, '0');
		const dd = String(day).padStart(2, '0');
		return `${year}-${m}-${dd}`;
	}
	function openCreateForDate(year: number, month: number, day: number) {
		goto(`/create?date=${isoDate(year, month, day)}`);
	}
	function openModal(post: Post) {
		selectedPost = post;
	}
	function onModalChanged() {
		loadPosts();
	}
	function onModalClose() {
		selectedPost = null;
	}
</script>
<svelte:head>
	<title>{$t('nav.calendar')} — VYUD Publisher</title>
</svelte:head>

<div class="max-w-screen-2xl mx-auto px-4 py-6 flex gap-6 flex-col xl:flex-row items-start">
	{#if onboardingVisible}
		<!-- Thin dismissible onboarding strip with X/3 progress -->
		<div class="w-full rounded-xl border border-white/10 bg-[#111114] px-5 py-3.5 flex flex-col md:flex-row md:items-center gap-3">
			<div class="flex items-center gap-3 shrink-0">
				<span class="font-mono text-[10px] px-2 py-1 rounded-full bg-[#0D7EFF]/15 text-[#4DA3FF] border border-[#0D7EFF]/30">{onboardingDoneCount}/3</span>
				<span class="text-sm font-semibold text-white whitespace-nowrap">{$t('cal.onboardingTitle')}</span>
			</div>
			<div class="flex flex-wrap items-center gap-2 flex-1">
				{#each [{ href: '/settings', label: $t('cal.onboardingStep1'), done: onboardingSteps[0] }, { href: '/generate', label: $t('cal.onboardingStep2'), done: onboardingSteps[1] }, { href: '/create', label: $t('cal.onboardingStep3'), done: onboardingSteps[2] }] as step, i}
					<a
						href={step.href}
						class="inline-flex items-center gap-2 font-mono text-xs px-3 py-1.5 rounded-md border transition-colors
							{step.done ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300' : 'border-white/10 text-gray-300 hover:border-[#0D7EFF]/50 hover:text-white'}"
					>
						<span class="font-bold">{i + 1}</span>{step.label}{#if step.done}<span>✓</span>{/if}
					</a>
				{/each}
			</div>
			<button
				on:click={dismissOnboarding}
				class="self-start md:self-auto w-7 h-7 rounded-md text-gray-500 hover:text-gray-200 hover:bg-white/5 transition-colors"
				aria-label="dismiss"
			>×</button>
		</div>
	{/if}

	<!-- Left sidebar (250px, collapsible on mobile) -->
	<aside class="w-full xl:w-[250px] shrink-0 xl:sticky xl:top-20 flex flex-col gap-4">
		<details open class="xl:open rounded-xl border border-white/10 bg-[#111114] overflow-hidden">
			<summary class="xl:hidden cursor-pointer select-none px-4 py-3 text-sm font-semibold text-gray-100">☰ {$t('cal.sidebar')}</summary>
			<div class="p-4 flex flex-col gap-4">
				<!-- Channels filter -->
				<div>
					<p class="font-mono text-[10px] uppercase tracking-wider text-gray-500 mb-2">{$t('cal.channels')}</p>
					<div class="flex flex-col gap-1">
						<button
							on:click={() => (channelFilter = '')}
							class="flex items-center gap-2 text-sm px-2.5 py-1.5 rounded-md border transition-colors text-left
								{channelFilter === '' ? 'border-[#0D7EFF]/50 bg-[#0D7EFF]/10 text-white' : 'border-transparent text-gray-300 hover:bg-white/5'}"
						>
							<span class="w-1.5 h-1.5 rounded-full bg-[#0D7EFF]"></span>
							{$t('cal.allChannels')}
						</button>
						{#each accounts as acc}
							<button
								on:click={() => (channelFilter = acc.id)}
								class="flex items-center gap-2 text-sm px-2.5 py-1.5 rounded-md border transition-colors text-left truncate
									{channelFilter === acc.id ? 'border-[#0D7EFF]/50 bg-[#0D7EFF]/10 text-white' : 'border-transparent text-gray-300 hover:bg-white/5'}"
							>
								<span class="shrink-0">{PLATFORM_ICONS[acc.platform] || '•'}</span>
								<span class="truncate">{acc.name}</span>
							</button>
						{/each}
					</div>
					<a
						href="/settings"
						class="mt-2 flex items-center justify-center gap-1.5 text-xs font-semibold px-2.5 py-2 rounded-lg border border-white/10 text-gray-200 hover:border-[#0D7EFF]/50 hover:text-white transition-colors"
					>+ {$t('cal.connectChannel')}</a>
				</div>

				<!-- Quota block -->
				<div>
					<p class="font-mono text-[10px] uppercase tracking-wider text-gray-500 mb-2">{$t('cal.quotas')}</p>
					{#if quotaLoading && !quota}
						<p class="text-xs text-gray-500">{$t('loading')}</p>
					{:else if quota}
						<div class="flex flex-col gap-2.5">
							{#each [{ q: quota.texts, label: $t('cal.quotaTexts') }, { q: quota.images, label: $t('cal.quotaImages') }, { q: quota.channels, label: $t('cal.quotaChannels') }] as item}
								<div>
									<div class="flex items-center justify-between text-[11px] mb-1">
										<span class="text-gray-400">{item.label}</span>
										<span class="font-mono text-gray-300">{quotaItem(item.q).used}/{quotaItem(item.q).limit === -1 ? '∞' : quotaItem(item.q).limit}</span>
									</div>
									<div class="h-1.5 rounded-full bg-white/[0.06] overflow-hidden">
										<div
											class="h-full rounded-full transition-all {quotaPercent(item.q) >= 90 ? 'bg-red-500' : 'bg-[#0D7EFF]'}"
											style="width: {quotaPercent(item.q)}%"
										></div>
									</div>
								</div>
							{/each}
						</div>
						<a
							href="/billing"
							class="mt-2 flex items-center justify-center text-xs font-semibold px-2.5 py-2 rounded-lg bg-[#0D7EFF] text-white hover:bg-[#2E8FFF] transition-colors"
						>⚡ {$t('cal.upgrade')}</a>
					{:else}
						<p class="text-xs text-gray-500">—</p>
					{/if}
				</div>

				<!-- Telegram notifications -->
				<a
					href="https://t.me/VyudPublisherBot"
					target="_blank"
					rel="noopener noreferrer"
					class="mt-auto flex items-center gap-2 px-2.5 py-2 rounded-lg text-xs text-gray-400 hover:text-gray-100 hover:bg-white/5 transition-colors"
				>
					<span class="text-[#29A9EB]">✈️</span>
					<span>{$t('cal.tgNotifications')}</span>
					<span class="font-mono text-[10px] text-gray-600">@VyudPublisherBot</span>
				</a>
			</div>
		</details>
	</aside>
	<!-- Main workspace -->
	<main class="flex-1 min-w-0 w-full rounded-xl border border-white/10 bg-[#111114]">
		<!-- Toolbar -->
		<div class="flex flex-wrap items-center justify-between gap-3 px-4 py-3 border-b border-white/10">
			<div class="flex items-center gap-2">
				<div class="flex rounded-lg border border-white/10 bg-[#09090B] p-0.5">
					{#each [{ id: 'week', label: $t('cal.viewWeek') }, { id: 'month', label: $t('cal.viewMonth') }, { id: 'queue', label: $t('cal.viewQueue') }] as v}
						<button
							on:click={() => (view = v.id)}
							class="font-mono text-xs px-3 py-1.5 rounded-md transition-colors
								{view === v.id ? 'bg-[#0D7EFF] text-white' : 'text-gray-400 hover:text-gray-100'}"
						>{v.label}</button>
					{/each}
				</div>
				{#if view !== 'queue'}
					<div class="flex items-center gap-1">
						<button
							on:click={() => (view === 'week' ? shiftWeek(-1) : prevMonth())}
							class="w-8 h-8 inline-flex items-center justify-center rounded-lg border border-white/10 text-gray-400 hover:text-gray-100 hover:bg-white/5 transition-colors"
						>‹</button>
						<button
							on:click={goToday}
							class="font-mono text-xs px-3 py-1.5 rounded-lg border border-white/10 text-gray-300 hover:text-white hover:bg-white/5 transition-colors"
						>{$t('cal.today')}</button>
						<button
							on:click={() => (view === 'week' ? shiftWeek(1) : nextMonth())}
							class="w-8 h-8 inline-flex items-center justify-center rounded-lg border border-white/10 text-gray-400 hover:text-gray-100 hover:bg-white/5 transition-colors"
						>›</button>
					</div>
					<h2 class="text-base font-semibold text-white tracking-tight capitalize hidden sm:block">
						{view === 'week' ? `${MONTHS[weekMonday.getMonth()]} ${weekMonday.getFullYear()}` : `${MONTHS[currentMonth]} ${currentYear}`}
					</h2>
				{/if}
			</div>
			<div class="flex items-center gap-2">
				<a
					href="/create"
					class="text-xs font-semibold text-white px-3 py-1.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors"
				>+ {$t('cal.createPost')}</a>
				<a
					href="/generate"
					class="text-xs font-semibold text-gray-200 px-3 py-1.5 rounded-lg border border-white/10 hover:border-[#0D7EFF]/50 hover:text-white transition-colors"
				>✨ {$t('cal.aiPlan')}</a>
			</div>
		</div>

		{#if loading}
			<div class="text-center py-16 text-gray-400">{$t('loading')}</div>
		{:else if error}
			<div class="text-center py-16 text-red-400">{error}</div>
		{:else if view === 'queue'}
			<!-- Queue view -->
			<div class="p-4 flex flex-col gap-2">
				{#if queuePosts.length === 0}
					<p class="text-sm text-gray-400 text-center py-10">{$t('cal.noScheduled')}</p>
				{:else}
					{#each queuePosts as post}
						<button
							type="button"
							on:click={() => openModal(post)}
							class="flex items-center gap-3 text-left rounded-lg border border-white/10 bg-[#09090B] px-3 py-2.5 hover:border-blue-500/40 transition-colors"
						>
							<span class="w-2 h-2 rounded-full shrink-0 {STATUS_DOT[post.status] || 'bg-gray-500'}"></span>
							<span class="w-6 h-6 shrink-0 rounded inline-flex items-center justify-center text-white text-[10px] font-bold {PLATFORM_COLORS[post.platform] || 'bg-gray-600'}">{PLATFORM_LABELS[post.platform] || '?'}</span>
							<span class="font-mono text-xs text-gray-400 shrink-0 w-28">{post.scheduled_at ? formatDay(post.scheduled_at) : '—'}</span>
							<span class="text-sm text-gray-200 truncate">{post.content}</span>
							<span class="ml-auto font-mono text-[10px] uppercase text-gray-500 shrink-0">{post.status}</span>
						</button>
					{/each}
				{/if}
			</div>
		{:else}
			<!-- Week / Month views -->
			<div class="p-4">
				<div class="grid grid-cols-7 gap-1.5 mb-2">
					{#each DAYS_SHORT as d}
						<div class="text-center font-mono text-[10px] uppercase tracking-wider text-gray-500 py-1">{d}</div>
					{/each}
				</div>
				{#if view === 'week'}
					<div class="grid grid-cols-7 gap-1.5">
						{#each Array(7) as _, i}
							{@const dayDate = new Date(weekMonday.getFullYear(), weekMonday.getMonth(), weekMonday.getDate() + i)}
							{@const dayPosts = postsForWeekDay(weekMonday, i)}
							<div
								class="min-h-[220px] rounded-lg border p-2 flex flex-col gap-1 transition-colors cursor-pointer
									{isTodayDate(dayDate) ? 'border-[#0D7EFF]/60 bg-[#0D7EFF]/5' : 'border-white/10 bg-[#09090B] hover:border-white/25'}"
								on:click={() => openCreateForDate(dayDate.getFullYear(), dayDate.getMonth(), dayDate.getDate())}
								on:keydown={() => {}}
								role="button"
								tabindex="0"
							>
								<div class="flex items-center justify-center mb-0.5">
									<span class="w-8 h-8 rounded-full inline-flex items-center justify-center text-xs font-semibold
										{isTodayDate(dayDate) ? 'bg-[#0D7EFF] text-white' : 'text-gray-400'}">
										{dayDate.getDate()}
									</span>
								</div>
								{#each dayPosts.slice(0, 5) as post}
									<button
										type="button"
										on:click|stopPropagation={() => openModal(post)}
										class="w-full text-left rounded-md border border-white/10 bg-[#111114] px-1.5 py-1 hover:border-blue-500/40 transition-colors"
									>
										<div class="flex items-center gap-1">
											<span class="w-1.5 h-1.5 rounded-full shrink-0 {STATUS_DOT[post.status] || 'bg-gray-500'}"></span>
											<span class="w-4 h-4 shrink-0 rounded inline-flex items-center justify-center text-white text-[8px] font-bold {PLATFORM_COLORS[post.platform] || 'bg-gray-600'}">{PLATFORM_LABELS[post.platform] || '?'}</span>
											<span class="font-mono text-[9px] text-gray-400">{post.scheduled_at ? formatTime(post.scheduled_at) : '—'}</span>
										</div>
										<p class="text-[10px] text-gray-300 line-clamp-2 mt-0.5">{post.content}</p>
									</button>
								{/each}
								{#if dayPosts.length > 5}
									<span class="font-mono text-[9px] text-gray-500 text-center">+{dayPosts.length - 5}</span>
								{/if}
							</div>
						{/each}
					</div>
				{:else}
					<div class="grid grid-cols-7 gap-1.5">
						{#each calendarDays as day}
							{#if day}
								{@const dayPosts = getPostsForDay(day)}
								<div
									class="min-h-[110px] rounded-lg border p-1.5 flex flex-col gap-1 transition-colors cursor-pointer
										{isToday(day) ? 'border-[#0D7EFF]/60 bg-[#0D7EFF]/5' : 'border-white/10 bg-[#09090B] hover:border-white/25'}"
									on:click={() => openCreateForDate(currentYear, currentMonth, day)}
									on:keydown={() => {}}
									role="button"
									tabindex="0"
								>
									<div class="flex items-center justify-start px-0.5">
										<span class="w-8 h-8 rounded-full inline-flex items-center justify-center text-xs font-semibold
											{isToday(day) ? 'bg-[#0D7EFF] text-white' : 'text-gray-400'}">
											{day}
										</span>
									</div>
									<div class="flex flex-col gap-1">
										{#each dayPosts.slice(0, 3) as post}
											<button
												type="button"
												on:click|stopPropagation={() => openModal(post)}
												class="w-full text-left rounded-md border border-white/10 bg-[#111114] px-1.5 py-1 hover:border-blue-500/40 transition-colors"
												title={post.platform === 'instagram' && post.status === 'scheduled' && !post.image_url ? `${$t('cal.missingImage')} — ${post.content?.slice(0, 60)}` : post.content?.slice(0, 60)}
											>
												<div class="flex items-center gap-1">
													<span class="w-1.5 h-1.5 rounded-full shrink-0 {STATUS_DOT[post.status] || 'bg-gray-500'}"></span>
													<span class="w-4 h-4 shrink-0 rounded inline-flex items-center justify-center text-white text-[8px] font-bold {PLATFORM_COLORS[post.platform] || 'bg-gray-600'}">{PLATFORM_LABELS[post.platform] || '?'}</span>
													<span class="font-mono text-[9px] text-gray-400">{post.scheduled_at ? formatTime(post.scheduled_at) : '—'}</span>
													{#if post.platform === 'instagram' && post.status === 'scheduled' && !post.image_url}
														<span class="ml-auto text-[9px] text-red-400">⚠</span>
													{/if}
												</div>
												<p class="text-[10px] text-gray-300 line-clamp-1 mt-0.5">{post.content}</p>
											</button>
										{/each}
										{#if dayPosts.length > 3}
											<span class="font-mono text-[9px] text-gray-500 text-center">+{dayPosts.length - 3}</span>
										{/if}
									</div>
								</div>
							{:else}
								<div class="min-h-[110px] rounded-lg border border-white/5 bg-transparent"></div>
							{/if}
						{/each}
					</div>
				{/if}

				<div class="mt-4 flex flex-wrap items-center gap-4 font-mono text-[10px] text-gray-500">
					{#each ['draft', 'scheduled', 'published'] as st}
						<span class="inline-flex items-center gap-1.5"><span class="w-2 h-2 rounded-full {STATUS_DOT[st]}"></span>{st}</span>
					{/each}
					<span class="ml-auto">{$t('cal.total')}: {totalPosts} · {$t('cal.scheduledCount')}: {scheduledCount}</span>
				</div>
			</div>
		{/if}
	</main>
</div>

{#if selectedPost}
	<PostModal
		post={selectedPost}
		{accounts}
		on:changed={onModalChanged}
		on:close={onModalClose}
	/>
{/if}

<script lang="ts">
	import { onMount } from 'svelte';
	import { apiFetch } from '$lib/api';
	import { lang } from '$lib/i18n';

	let L: any;
	$: L = $lang === 'ru'
		? {
			title: 'Черновики', h1: 'Черновики и расписание', sub: 'Все посты в одном месте: править, переносить, удалять',
			stAll: 'Все', stDraft: 'Черновики', stScheduled: 'Запланированные', stPublished: 'Опубликованные', stFailed: 'Упавшие', stArchived: 'Архив',
			sDraft: 'Черновик', sScheduled: 'Запланирован', sRetrying: 'Ретрай', sPublished: 'Опубликован', sFailed: 'Упал', sArchived: 'В архиве',
			errLoad: 'Ошибка загрузки', saved: 'Сохранено', err: 'Ошибка', rescheduled: 'Перепланировано на запуск', toDraft: 'Возвращён в черновики', archived: 'Отправлен в архив', deleted: 'Удалено',
			loading: 'Загрузка...', empty: 'Нет постов под выбранные фильтры',
			retry: (n: number, d: string) => `· попытка ${n}, следующая ${d}`, retries: (n: number) => `· ${n} ретраев`, slot: (d: string) => `· слот ${d}`,
			launch: '🚀 Запустить', toDraftBtn: '↩ В черновики', toDraftPause: '⏸ В черновики', archiveBtn: '🗄 В архив',
			archiveTitle: 'Скрыть из очереди, запись сохранится', edit: '✏️ Редактировать', deleteQ: 'Удалить?',
			noAccount: '— Без аккаунта —', save: 'Сохранить', cancel: 'Отмена', platAll: 'Все'
		}
		: {
			title: 'Drafts', h1: 'Drafts & schedule', sub: 'All posts in one place: edit, reschedule, delete',
			stAll: 'All', stDraft: 'Drafts', stScheduled: 'Scheduled', stPublished: 'Published', stFailed: 'Failed', stArchived: 'Archive',
			sDraft: 'Draft', sScheduled: 'Scheduled', sRetrying: 'Retrying', sPublished: 'Published', sFailed: 'Failed', sArchived: 'Archived',
			errLoad: 'Load error', saved: 'Saved', err: 'Error', rescheduled: 'Rescheduled for launch', toDraft: 'Moved back to drafts', archived: 'Sent to archive', deleted: 'Deleted',
			loading: 'Loading...', empty: 'No posts match the selected filters',
			retry: (n: number, d: string) => `· attempt ${n}, next ${d}`, retries: (n: number) => `· ${n} retries`, slot: (d: string) => `· slot ${d}`,
			launch: '🚀 Launch', toDraftBtn: '↩ To drafts', toDraftPause: '⏸ To drafts', archiveBtn: '🗄 Archive',
			archiveTitle: 'Hide from the queue, the record stays', edit: '✏️ Edit', deleteQ: 'Delete?',
			noAccount: '— No account —', save: 'Save', cancel: 'Cancel', platAll: 'All'
		};

	type Account = { id: string; name: string; platform: string };
	type Post = {
		id: string;
		platform: string;
		status: string;
		content: string;
		image_url: string | null;
		scheduled_at: string | null;
		published_at: string | null;
		created_at: string;
		account_id: string | null;
		retry_count: number;
		next_retry_at: string | null;
		last_error: string | null;
		platform_post_id: string | null;
	};

	let posts: Post[] = [];
	let accounts: Account[] = [];
	let loading = true;
	let filterStatus: 'all' | 'draft' | 'scheduled' | 'published' | 'failed' | 'retrying' | 'archived' = 'all';
	let filterPlatform: 'all' | 'telegram' | 'linkedin' | 'vk' | 'instagram' | 'x' | 'ok' | 'blog' | 'dzen' = 'all';
	let error = '';
	let successMsg = '';

	// Inline edit state
	let editingId: string | null = null;
	let editContent = '';
	let editScheduledAt = '';
	let editAccountId = '';
	let saving = false;
	let confirmDeleteId: string | null = null;

	const STATUS_LABELS = {
		draft:     { labelKey: 'sDraft',     color: 'bg-gray-700 text-gray-300' },
		scheduled: { labelKey: 'sScheduled', color: 'bg-blue-900/40 text-blue-300' },
		retrying:  { labelKey: 'sRetrying',       color: 'bg-amber-900/40 text-amber-300' },
		published: { labelKey: 'sPublished',  color: 'bg-green-900/40 text-green-300' },
		failed:    { labelKey: 'sFailed',         color: 'bg-red-900/40 text-red-300' },
		archived:  { labelKey: 'sArchived',     color: 'bg-gray-800 text-gray-500' },
	};

	$: PLATFORM_LABELS = { telegram: 'TG', linkedin: 'LI', vk: 'VK', instagram: 'IG', x: 'X', ok: 'OK', blog: $lang === 'ru' ? 'Блог' : 'Blog', dzen: $lang === 'ru' ? 'Дзен' : 'Dzen' };

	// Архив скрыт из «Все» намеренно: списанный пост — не очередь.
	// Он виден только на своей вкладке.
	$: filteredPosts = posts.filter(p =>
		(filterStatus === 'all' ? p.status !== 'archived' : p.status === filterStatus) &&
		(filterPlatform === 'all' || p.platform === filterPlatform)
	);

	$: counts = {
		all: posts.filter(p => p.status !== 'archived').length,
		archived: posts.filter(p => p.status === 'archived').length,
		draft: posts.filter(p => p.status === 'draft').length,
		scheduled: posts.filter(p => p.status === 'scheduled' || p.status === 'retrying').length,
		published: posts.filter(p => p.status === 'published').length,
		failed: posts.filter(p => p.status === 'failed').length,
	};

	const STATUS_FILTER_DEFS = [
		{ key: 'all', labelKey: 'stAll' },
		{ key: 'draft', labelKey: 'stDraft' },
		{ key: 'scheduled', labelKey: 'stScheduled' },
		{ key: 'published', labelKey: 'stPublished' },
		{ key: 'failed', labelKey: 'stFailed' },
		{ key: 'archived', labelKey: 'stArchived' },
	];
	$: statusFilters = STATUS_FILTER_DEFS.map(function (f) {
		return Object.assign({}, f, { label: L[f.labelKey], count: counts[f.key] || 0 });
	});

	function setStatus(key: string) { filterStatus = key as any; }
	function setPlatform(p: string) { filterPlatform = p as any; }

	async function load() {
		loading = true;
		try {
			// Бэкенд по умолчанию не отдаёт archived — их надо спросить отдельно.
			const [pRes, arRes, aRes] = await Promise.all([
				apiFetch('/api/posts/'),
				apiFetch('/api/posts/?status=archived'),
				apiFetch('/api/accounts/'),
			]);
			if (pRes.ok) posts = await pRes.json();
			if (arRes.ok) posts = posts.concat(await arRes.json());
			if (aRes.ok) accounts = await aRes.json();
		} catch (e: any) { error = e.message || L.errLoad; }
		loading = false;
	}

	function startEdit(p: Post) {
		editingId = p.id;
		editContent = p.content;
		editScheduledAt = p.scheduled_at ? toLocalInput(p.scheduled_at) : '';
		editAccountId = p.account_id || '';
		error = ''; successMsg = '';
	}

	function cancelEdit() {
		editingId = null;
		editContent = '';
		editScheduledAt = '';
	}

	function toLocalInput(iso: string): string {
		// "2026-04-28T07:00:00+00:00" → "2026-04-28T10:00" (local)
		const d = new Date(iso);
		const pad = (n: number) => String(n).padStart(2, '0');
		return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
	}

	async function saveEdit() {
		if (!editingId) return;
		saving = true; error = '';
		const payload: Record<string, any> = { content: editContent };
		if (editScheduledAt) payload.scheduled_at = new Date(editScheduledAt).toISOString();
		if (editAccountId) payload.account_id = editAccountId;
		try {
			const res = await apiFetch(`/api/posts/${editingId}`, {
				method: 'PATCH',
				body: JSON.stringify(payload),
			});
			if (res.ok) {
				successMsg = L.saved;
				cancelEdit();
				await load();
			} else {
				const d = await res.json();
				error = d.detail || L.err;
			}
		} catch (e: any) { error = e.message; }
		saving = false;
	}

	async function reschedule(p: Post, status: 'scheduled' | 'draft', when?: Date) {
		const payload: Record<string, any> = { status };
		if (status === 'scheduled') {
			payload.scheduled_at = (when ?? new Date(Date.now() + 60_000)).toISOString();
		}
		try {
			const res = await apiFetch(`/api/posts/${p.id}`, {
				method: 'PATCH',
				body: JSON.stringify(payload),
			});
			if (res.ok) {
				successMsg = status === 'scheduled' ? L.rescheduled : L.toDraft;
				await load();
			} else {
				const d = await res.json();
				error = d.detail || L.err;
			}
		} catch (e: any) { error = e.message; }
	}

	// failed/archived → draft: бэкенд сам обнуляет scheduled_at и retry-поля.
	// Обычный PATCH тут не подходит — он отбивает failed с 409.
	async function toDraft(p: Post) {
		try {
			const res = await apiFetch(`/api/posts/${p.id}/draft`, { method: 'POST' });
			if (res.ok) {
				successMsg = L.toDraft;
				await load();
			} else {
				const d = await res.json();
				error = d.detail || L.err;
			}
		} catch (e: any) { error = e.message; }
	}

	// Списать пост: запись остаётся, меняется только статус. Обратимо через toDraft.
	async function archive(p: Post) {
		try {
			const res = await apiFetch(`/api/posts/${p.id}/archive`, { method: 'POST' });
			if (res.ok) {
				successMsg = L.archived;
				await load();
			} else {
				const d = await res.json();
				error = d.detail || L.err;
			}
		} catch (e: any) { error = e.message; }
	}

	async function deletePost(id: string) {
		try {
			const res = await apiFetch(`/api/posts/${id}`, { method: 'DELETE' });
			if (res.ok || res.status === 204) {
				successMsg = L.deleted;
				await load();
			} else {
				const d = await res.json();
				error = d.detail || L.err;
			}
		} catch (e: any) { error = e.message; }
		confirmDeleteId = null;
	}

	function formatDate(iso: string | null): string {
		if (!iso) return '—';
		const d = new Date(iso);
		const pad = (n: number) => String(n).padStart(2, '0');
		return pad(d.getDate()) + '.' + pad(d.getMonth() + 1) + '.' + d.getFullYear() + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
	}

	function accountName(id: string | null): string {
		if (!id) return '';
		const acc = accounts.find(a => a.id === id);
		return acc ? acc.name : '';
	}

	onMount(load);
</script>

<svelte:head><title>{L.title} — VYUD Publisher</title></svelte:head>

<div class="max-w-screen-xl mx-auto px-4 py-8">
	<div class="mb-6">
		<h1 class="text-2xl font-bold text-gray-100">{L.h1}</h1>
		<p class="text-sm text-gray-400 mt-1">{L.sub}</p>
	</div>

	<!-- Filters -->
	<div class="flex items-center justify-between mb-4 flex-wrap gap-3">
		<div class="flex gap-1.5 flex-wrap">
			{#each statusFilters as f}
				<button on:click={() => setStatus(f.key)}
					class="px-3 py-1.5 rounded-lg text-xs font-medium transition-colors {filterStatus === f.key ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}">
					{f.label} <span class="opacity-60">{f.count}</span>
				</button>
			{/each}
		</div>
		<div class="flex gap-1.5">
			{#each ['all','telegram','linkedin','vk','instagram','x','ok','blog','dzen'] as plat}
				<button on:click={() => setPlatform(plat)}
					class="px-2.5 py-1 rounded-lg text-xs font-medium transition-colors {filterPlatform === plat ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-400 hover:bg-gray-700'}">
					{plat === 'all' ? L.platAll : (PLATFORM_LABELS[plat] || plat)}
				</button>
			{/each}
		</div>
	</div>

	{#if successMsg}
		<div class="bg-green-900/40 border border-green-700 rounded-xl px-4 py-3 text-sm text-green-300 mb-3">{successMsg}</div>
	{/if}
	{#if error}
		<div class="bg-red-900/40 border border-red-700 rounded-xl px-4 py-3 text-sm text-red-300 mb-3">{error}</div>
	{/if}

	{#if loading}
		<p class="text-sm text-gray-500">{L.loading}</p>
	{:else if filteredPosts.length === 0}
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-12 text-center">
			<p class="text-4xl mb-3">📭</p>
			<p class="text-gray-400 text-sm">{L.empty}</p>
		</div>
	{:else}
		<div class="flex flex-col gap-3">
			{#each filteredPosts as p (p.id)}
				<div class="bg-gray-900 border border-gray-800 rounded-2xl p-4 flex flex-col gap-3">
					<!-- Header row -->
					<div class="flex items-center justify-between gap-2 flex-wrap">
						<div class="flex items-center gap-2 flex-wrap text-xs">
							<span class="px-2 py-0.5 rounded-md font-semibold {STATUS_LABELS[p.status]?.color || 'bg-gray-700'}">
								{L[STATUS_LABELS[p.status]?.labelKey || ''] || p.status}
							</span>
							<span class="text-gray-400 font-medium">{PLATFORM_LABELS[p.platform] || p.platform}</span>
							{#if p.account_id}
								<span class="text-gray-500">· {accountName(p.account_id)}</span>
							{/if}
							{#if p.status === 'retrying'}
								<span class="text-amber-300">{L.retry(p.retry_count + 1, formatDate(p.next_retry_at))}</span>
							{:else if p.status === 'scheduled'}
								<span class="text-blue-300">· {formatDate(p.scheduled_at)}</span>
							{:else if p.status === 'published'}
								<span class="text-green-400">· {formatDate(p.published_at || p.scheduled_at)}</span>
							{:else if p.status === 'failed'}
								<span class="text-red-400">{L.retries(p.retry_count)}</span>
							{:else if p.status === 'archived'}
								<span class="text-gray-500">{L.slot(formatDate(p.scheduled_at))}</span>
							{/if}
						</div>
						<div class="flex gap-1.5 shrink-0">
							{#if editingId !== p.id}
								{#if p.status === 'draft'}
									<button on:click={() => reschedule(p, 'scheduled')}
										class="text-xs bg-blue-700 hover:bg-blue-600 text-white px-2.5 py-1 rounded-lg transition-colors">
										{L.launch}
									</button>
								{/if}
								{#if p.status === 'failed' || p.status === 'archived'}
									<button on:click={() => toDraft(p)}
										class="text-xs bg-gray-700 hover:bg-gray-600 text-gray-200 px-2.5 py-1 rounded-lg transition-colors">
										{L.toDraftBtn}
									</button>
								{/if}
								{#if p.status === 'failed' || p.status === 'draft'}
									<button on:click={() => archive(p)} title={L.archiveTitle}
										class="text-xs bg-gray-800 hover:bg-gray-700 text-gray-400 px-2.5 py-1 rounded-lg transition-colors">
										{L.archiveBtn}
									</button>
								{/if}
								{#if p.status === 'scheduled' || p.status === 'retrying'}
									<button on:click={() => reschedule(p, 'draft')}
										class="text-xs bg-gray-700 hover:bg-gray-600 text-gray-200 px-2.5 py-1 rounded-lg transition-colors">
										{L.toDraftPause}
									</button>
								{/if}
								{#if p.status === 'draft' || p.status === 'scheduled'}
									<button on:click={() => startEdit(p)}
										class="text-xs bg-gray-700 hover:bg-gray-600 text-gray-200 px-2.5 py-1 rounded-lg transition-colors">
										{L.edit}
									</button>
								{/if}
								{#if p.status !== 'draft' && p.status !== 'scheduled'}
									<!-- удаление только для draft/scheduled; failed → архив, не корзина -->
								{:else if confirmDeleteId === p.id}
									<button on:click={() => deletePost(p.id)}
										class="text-xs bg-red-700 hover:bg-red-600 text-white px-2.5 py-1 rounded-lg">
										{L.deleteQ}
									</button>
									<button on:click={() => confirmDeleteId = null}
										class="text-xs bg-gray-700 text-gray-300 px-2.5 py-1 rounded-lg">×</button>
								{:else}
									<button on:click={() => confirmDeleteId = p.id}
										class="text-xs bg-red-900/40 hover:bg-red-900/60 text-red-300 px-2.5 py-1 rounded-lg transition-colors">
										🗑
									</button>
								{/if}
							{/if}
						</div>
					</div>

					<!-- Body: edit mode or display -->
					{#if editingId === p.id}
						<textarea bind:value={editContent} rows="6"
							class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
						<div class="grid grid-cols-1 md:grid-cols-2 gap-2">
							<input type="datetime-local" bind:value={editScheduledAt}
								class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
							<select bind:value={editAccountId}
								class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								<option value="">{L.noAccount}</option>
								{#each accounts.filter(a => a.platform === p.platform) as acc}
									<option value={acc.id}>{acc.name}</option>
								{/each}
							</select>
						</div>
						<div class="flex gap-2">
							<button on:click={saveEdit} disabled={saving}
								class="bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white text-xs font-semibold px-4 py-2 rounded-xl transition-colors">
								{saving ? '...' : L.save}
							</button>
							<button on:click={cancelEdit}
								class="bg-gray-700 hover:bg-gray-600 text-gray-200 text-xs font-semibold px-4 py-2 rounded-xl transition-colors">
								{L.cancel}
							</button>
						</div>
					{:else}
						<p class="text-sm text-gray-200 whitespace-pre-wrap line-clamp-6">{p.content}</p>
						{#if p.image_url}
							<!-- self-start cancels the flex-col stretch (which would force full width);
							     object-contain + bounded box keeps any aspect ratio undistorted. -->
							<img src={p.image_url} alt="" class="max-h-48 max-w-xs w-auto self-start object-contain rounded-lg border border-gray-800" loading="lazy" />
						{/if}
						{#if (p.status === 'failed' || p.status === 'retrying') && p.last_error}
							<div class="text-xs text-red-300 bg-red-900/20 border border-red-900/40 rounded-lg px-3 py-2 break-words">
								⚠️ {p.last_error}
							</div>
						{:else if p.status === 'published' && p.last_error}
							<!-- A published post carries last_error only when the post itself went
							     out and something after it did not — an attachment that failed to
							     send. Amber, not red: nothing needs republishing, but the file has
							     to go out by hand. Without this the failure would be invisible. -->
							<div class="text-xs text-amber-300 bg-amber-900/20 border border-amber-900/40 rounded-lg px-3 py-2 break-words">
								⚠️ {p.last_error}
							</div>
						{/if}
					{/if}
				</div>
			{/each}
		</div>
	{/if}
</div>

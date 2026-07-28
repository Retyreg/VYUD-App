<script lang="ts">
	import { onMount } from 'svelte';
	import { apiFetch } from '$lib/api';
	import { t } from '$lib/i18n';

	type Account = { id: string; name: string; platform: string };

	let content = '';
	let platform = 'telegram';
	let accountId = '';
	let scheduledAt = '';
	let accounts: Account[] = [];
	let loading = false;
	let error = '';
	let success = '';

	// Media
	let imageUrl = '';
	let imagePreview = '';
	let uploadingImage = false;
	let fileInput: HTMLInputElement;

	// Attachments — Telegram sends each one as a follow-up message after the post.
	type Attachment = { url: string; filename: string; size?: number };
	const MAX_ATTACHMENTS = 5; // mirrors routers/posts.py MAX_ATTACHMENTS
	let attachments: Attachment[] = [];
	let uploadingDoc = false;
	let docInput: HTMLInputElement;

	const PLATFORMS = [
		{ value: 'telegram', label: 'Telegram' },
		{ value: 'linkedin', label: 'LinkedIn' },
		{ value: 'vk', label: 'VK' },
		{ value: 'instagram', label: 'Instagram' },
		{ value: 'x', label: 'X (Twitter)' },
		{ value: 'ok', label: 'Одноклассники' }
	];

	onMount(async () => {
		try {
			const res = await apiFetch('/api/accounts/');
			if (res.ok) accounts = await res.json();
		} catch {}
	});

	$: filteredAccounts = accounts.filter((a) => a.platform === platform);

	async function handleFileSelect(e: Event) {
		const input = e.target as HTMLInputElement;
		const file = input.files?.[0];
		if (!file) return;

		// Local preview
		imagePreview = URL.createObjectURL(file);
		uploadingImage = true;
		error = '';

		try {
			const form = new FormData();
			form.append('file', file);
			const res = await apiFetch('/api/media/upload', { method: 'POST', body: form });
			const data = await res.json();
			if (!res.ok) { error = (typeof data.detail === 'string' && data.detail) || 'Не удалось загрузить изображение'; imagePreview = ''; return; }
			imageUrl = data.url;
		} catch (e: any) {
			error = e.message || 'Upload error';
			imagePreview = '';
		} finally {
			uploadingImage = false;
		}
	}

	function removeImage() {
		imageUrl = '';
		imagePreview = '';
		if (fileInput) fileInput.value = '';
	}

	// Only Telegram has a sendDocument-style API — the backend rejects
	// attachments anywhere else, so drop them when the platform changes.
	$: if (platform !== 'telegram' && attachments.length) attachments = [];

	async function handleDocSelect(e: Event) {
		const input = e.target as HTMLInputElement;
		const files = Array.from(input.files ?? []);
		if (!files.length) return;
		if (attachments.length + files.length > MAX_ATTACHMENTS) {
			error = `Можно прикрепить не больше ${MAX_ATTACHMENTS} файлов`;
			input.value = '';
			return;
		}

		uploadingDoc = true;
		error = '';
		try {
			for (const file of files) {
				const form = new FormData();
				form.append('file', file);
				const res = await apiFetch('/api/media/upload-document', { method: 'POST', body: form });
				const data = await res.json();
				if (!res.ok) {
					error = (typeof data.detail === 'string' && data.detail) || 'Не удалось загрузить файл';
					return;
				}
				attachments = [...attachments, { url: data.url, filename: data.filename, size: data.size }];
			}
		} catch (e: any) {
			error = e.message || 'Upload error';
		} finally {
			uploadingDoc = false;
			input.value = '';
		}
	}

	function removeAttachment(index: number) {
		attachments = attachments.filter((_, i) => i !== index);
	}

	function clearAttachments() {
		attachments = [];
		if (docInput) docInput.value = '';
	}

	function humanSize(bytes: number | undefined): string {
		if (!bytes) return '';
		return bytes < 1024 * 1024
			? `${Math.max(1, Math.round(bytes / 1024))} KB`
			: `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
	}

	async function submitPost() {
		error = ''; success = '';
		if (!content.trim()) { error = $t('create.enterContent'); return; }
		if (uploadingImage || uploadingDoc) { error = 'Подожди, файл ещё загружается'; return; }
		loading = true;
		try {
			const body: Record<string, any> = {
				content,
				platform,
				status: scheduledAt ? 'scheduled' : 'draft'
			};
			if (accountId) body.account_id = accountId;
			if (scheduledAt) body.scheduled_at = new Date(scheduledAt).toISOString();
			if (imageUrl) body.image_url = imageUrl;
			if (attachments.length) body.attachments = attachments;

			const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify(body) });
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Error'; return; }
			success = scheduledAt ? $t('create.scheduled') : $t('create.saved');
			content = ''; scheduledAt = ''; accountId = ''; removeImage(); clearAttachments();
		} catch (e: any) {
			error = e.message || 'Network error';
		} finally {
			loading = false;
		}
	}

	async function publishNow() {
		error = ''; success = '';
		if (!content.trim()) { error = $t('create.enterContent'); return; }
		if (!accountId) { error = $t('create.selectAccount'); return; }
		if (uploadingImage || uploadingDoc) { error = 'Подожди, файл ещё загружается'; return; }
		loading = true;
		try {
			// 1. Create the post as a draft. Marking status:'published' here only
			//    writes the DB row — it does NOT send to the platform.
			const body: Record<string, any> = { content, platform, account_id: accountId, status: 'draft' };
			if (imageUrl) body.image_url = imageUrl;
			if (attachments.length) body.attachments = attachments;
			const createRes = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify(body) });
			const created = await createRes.json();
			if (!createRes.ok) { error = created.detail || 'Error'; return; }

			// 2. Actually publish it through the real pipeline (sends to Telegram/LinkedIn/…).
			const pubRes = await apiFetch(`/api/posts/${created.id}/publish`, { method: 'POST' });
			const published = await pubRes.json();
			if (!pubRes.ok) { error = published.detail || 'Не удалось опубликовать'; return; }
			if (published.status !== 'published') {
				error = `Публикация не удалась (статус: ${published.status}). Подробности — в Черновиках.`;
				return;
			}
			success = $t('create.published');
			content = ''; accountId = ''; removeImage(); clearAttachments();
		} catch (e: any) {
			error = e.message || 'Network error';
		} finally {
			loading = false;
		}
	}
</script>

<svelte:head>
	<title>{$t('create.title')} — VYUD Publisher</title>
</svelte:head>

<div class="max-w-3xl mx-auto px-4 py-8">
	<div class="mb-6">
		<h1 class="text-2xl font-bold text-gray-100">{$t('create.title')}</h1>
		<p class="text-sm text-gray-400 mt-1">{$t('create.subtitle')}</p>
	</div>

	<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-5">

		<!-- Platform -->
		<div>
			<label class="block text-sm text-gray-400 mb-2">{$t('create.platform')}</label>
			<div class="flex gap-2">
				{#each PLATFORMS as p}
					<button on:click={() => { platform = p.value; accountId = ''; }}
						class="px-4 py-2 rounded-xl text-sm font-medium transition-colors {platform === p.value ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}"
					>{p.label}</button>
				{/each}
			</div>
		</div>

		<!-- Account -->
		{#if filteredAccounts.length > 0}
			<div>
				<label class="block text-sm text-gray-400 mb-2">{$t('create.account')}</label>
				<select bind:value={accountId} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					<option value="">{$t('selectAccount')}</option>
					{#each filteredAccounts as acc}<option value={acc.id}>{acc.name}</option>{/each}
				</select>
			</div>
		{:else}
			<p class="text-xs text-yellow-400 bg-yellow-900/20 border border-yellow-800 rounded-xl px-4 py-2">
				{$t('create.noAccounts')} {platform}.
				<a href="/settings" class="underline hover:text-yellow-300">{$t('create.addInSettings')}</a>
			</p>
		{/if}

		<!-- Content -->
		<div>
			<label class="block text-sm text-gray-400 mb-2">{$t('create.content')}</label>
			<textarea bind:value={content} rows="8" placeholder={$t('create.enterContent')}
				class="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-3 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
			<p class="text-right text-xs text-gray-500 mt-1">{content.length} {$t('chars')}</p>
		</div>

		<!-- Image upload -->
		<div>
			<label class="block text-sm text-gray-400 mb-2">Изображение (необязательно)</label>

			{#if imagePreview}
				<div class="relative inline-block">
					<img src={imagePreview} alt="Preview" class="max-h-48 max-w-xs object-contain rounded-xl border border-gray-700"/>
					<button on:click={removeImage}
						class="absolute -top-2 -right-2 w-6 h-6 bg-red-600 hover:bg-red-500 text-white rounded-full flex items-center justify-center text-xs font-bold shadow-lg transition-colors">×</button>
					{#if uploadingImage}
						<div class="absolute inset-0 bg-gray-900/70 rounded-xl flex items-center justify-center">
							<span class="text-xs text-gray-300 animate-pulse">Загрузка...</span>
						</div>
					{/if}
				</div>
				{#if imageUrl && !uploadingImage}
					<p class="text-xs text-green-400 mt-2">✓ Загружено</p>
				{/if}
			{:else}
				<label class="flex items-center gap-3 cursor-pointer w-fit bg-gray-800 hover:bg-gray-700 border border-gray-700 border-dashed rounded-xl px-4 py-3 transition-colors">
					<svg xmlns="http://www.w3.org/2000/svg" class="w-5 h-5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
						<path stroke-linecap="round" stroke-linejoin="round" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"/>
					</svg>
					<span class="text-sm text-gray-400">Выбрать изображение</span>
					<input bind:this={fileInput} type="file" accept="image/jpeg,image/png,image/gif,image/webp" class="hidden" on:change={handleFileSelect}/>
				</label>
				<p class="text-xs text-gray-600 mt-1">JPG, PNG, GIF, WebP — до 10 МБ</p>
			{/if}
		</div>

		<!-- Attachments (Telegram only — sent as follow-up messages) -->
		{#if platform === 'telegram'}
			<div>
				<label class="block text-sm text-gray-400 mb-2">Файлы (необязательно)</label>
				{#if attachments.length}
					<ul class="space-y-1 mb-2">
						{#each attachments as file, i}
							<li class="flex items-center gap-2 bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5">
								<span class="text-sm text-gray-200 truncate flex-1" title={file.filename}>📎 {file.filename}</span>
								<span class="text-xs text-gray-500 shrink-0">{humanSize(file.size)}</span>
								<button on:click={() => removeAttachment(i)} disabled={loading || uploadingDoc}
									aria-label="Убрать файл"
									class="text-gray-500 hover:text-red-400 transition-colors text-sm disabled:opacity-50">✕</button>
							</li>
						{/each}
					</ul>
				{/if}
				{#if attachments.length < MAX_ATTACHMENTS}
					<label class="flex items-center gap-3 cursor-pointer w-fit bg-gray-800 hover:bg-gray-700 border border-gray-700 border-dashed rounded-xl px-4 py-3 transition-colors">
						<span class="text-sm text-gray-400">{uploadingDoc ? 'Загрузка…' : '📎 Прикрепить файл'}</span>
						<input bind:this={docInput} type="file" multiple
							accept=".md,.txt,.csv,.json,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip"
							class="hidden" on:change={handleDocSelect} disabled={loading || uploadingDoc}/>
					</label>
				{/if}
				<p class="text-xs text-gray-600 mt-1">Уйдут в канал отдельными сообщениями после поста — до 20 МБ каждый</p>
			</div>
		{/if}

		<!-- Schedule -->
		<div>
			<label class="block text-sm text-gray-400 mb-2">{$t('create.schedule')}</label>
			<input type="datetime-local" bind:value={scheduledAt}
				class="bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"/>
		</div>

		{#if error}
			<div class="bg-red-900/40 border border-red-700 rounded-xl px-4 py-3 text-sm text-red-300">{error}</div>
		{/if}
		{#if success}
			<div class="bg-green-900/40 border border-green-700 rounded-xl px-4 py-3 text-sm text-green-300">{success}</div>
		{/if}

		<div class="flex gap-3 flex-wrap">
			<button on:click={submitPost} disabled={loading || uploadingImage || uploadingDoc}
				class="flex-1 bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors text-sm">
				{scheduledAt ? $t('create.schedule_btn') : $t('create.draft')}
			</button>
			<button on:click={publishNow} disabled={loading || !accountId || uploadingImage || uploadingDoc}
				class="flex-1 bg-green-700 hover:bg-green-600 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors text-sm">
				{$t('create.publishNow')}
			</button>
		</div>
	</div>
</div>

<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { goto } from '$app/navigation';
	import { apiFetch, getToken } from '$lib/api';
	import { t, lang } from '$lib/i18n';

	type ReelJob = {
		id: string;
		source_type: 'screen_recording' | 'long_video';
		source_url: string;
		source_public_url?: string;
		duration_sec: number | null;
		trim_start_sec: number | null;
		trim_end_sec: number | null;
		language: string | null;
		transcript: any;
		hook_text: string | null;
		caption_theme: { preset?: string; [key: string]: any } | null;
		layout: 'crop' | 'blur_pad';
		status: string;
		output_url: string | null;
		thumbnail_url: string | null;
		error: string | null;
		post_id: string | null;
		created_at: string;
	};

	type Account = { id: string; name: string; platform: string };
	type Preset = { id: string; labels: Record<string, string>; theme: Record<string, any> };

	let jobs: ReelJob[] = [];
	let accounts: Account[] = [];
	let accountId = '';
	let presets: Preset[] = [];
	let presetId = 'brand';
	let selected: ReelJob | null = null;
	let error = '';
	let success = '';

	// Upload state
	let dragOver = false;
	let uploading = false;
	let uploadPct = 0;
	let sourceType: 'screen_recording' | 'long_video' = 'screen_recording';
	let fileInput: HTMLInputElement;

	// Config state (bound when a job is selected)
	let hookText = '';
	let layout: 'crop' | 'blur_pad' = 'blur_pad';
	let trimStart = 0;
	let trimEnd = 0;
	let rendering = false;
	let sendingToPost = false;

	let pollTimer: ReturnType<typeof setInterval> | null = null;
	const ACTIVE = ['created', 'uploaded', 'transcribing', 'render_queued', 'rendering'];

	onMount(async () => {
		try {
			const res = await apiFetch('/api/accounts/');
			if (res.ok) accounts = await res.json();
		} catch {}
		try {
			const res = await apiFetch('/api/reels/presets');
			if (res.ok) presets = await res.json();
		} catch {}
		await refresh();
		pollTimer = setInterval(async () => {
			if (jobs.some((j) => ACTIVE.includes(j.status))) await refresh();
		}, 3000);
	});
	onDestroy(() => { if (pollTimer) clearInterval(pollTimer); });

	async function refresh() {
		try {
			const res = await apiFetch('/api/reels/');
			if (!res.ok) return;
			jobs = await res.json();
			if (selected) {
				const fresh = jobs.find((j) => j.id === selected!.id);
				if (fresh) {
					const wasConfigurable = isConfigurable(selected);
					selected = fresh;
					if (!wasConfigurable && isConfigurable(fresh)) initConfig(fresh);
				}
			}
		} catch {}
	}

	// V1: only Telegram can post video attachments, so the picker is TG-only.
	$: tgAccounts = accounts.filter((a) => a.platform === 'telegram');
	$: if (!accountId && tgAccounts.length === 1) accountId = tgAccounts[0].id;

	function isConfigurable(j: ReelJob | null) {
		return !!j && ['range', 'done', 'failed'].includes(j.status);
	}

	function initConfig(j: ReelJob) {
		hookText = j.hook_text || firstWords(j) || '';
		layout = j.layout || 'blur_pad';
		presetId = j.caption_theme?.preset || 'brand';
		trimStart = j.trim_start_sec ?? 0;
		trimEnd = j.trim_end_sec ?? j.duration_sec ?? 0;
	}

	function firstWords(j: ReelJob): string {
		const seg = j.transcript?.segments?.[0];
		if (!seg?.text) return '';
		return seg.text.split(/\s+/).slice(0, 6).join(' ');
	}

	function selectJob(j: ReelJob) {
		selected = j;
		error = ''; success = '';
		if (isConfigurable(j)) initConfig(j);
	}

	// --- Upload flow: signed URL -> direct PUT to Storage -> ingest ---------

	function onDrop(e: DragEvent) {
		e.preventDefault();
		dragOver = false;
		const file = e.dataTransfer?.files?.[0];
		if (file) startUpload(file);
	}

	function onFilePick(e: Event) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (file) startUpload(file);
	}

	async function startUpload(file: File) {
		error = ''; success = '';
		if (!file.type.startsWith('video/')) { error = $t('reels.errNotVideo'); return; }
		uploading = true;
		uploadPct = 0;
		try {
			const res = await apiFetch('/api/reels/upload', {
				method: 'POST',
				body: JSON.stringify({
					filename: file.name,
					content_type: file.type,
					size_bytes: file.size,
					source_type: sourceType
				})
			});
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Upload error'; return; }

			await putWithProgress(data.upload_url, file);

			const ing = await apiFetch(`/api/reels/${data.job_id}/ingest`, { method: 'POST' });
			const ingData = await ing.json();
			if (!ing.ok) { error = ingData.detail || 'Ingest error'; return; }

			await refresh();
			const fresh = jobs.find((j) => j.id === data.job_id);
			if (fresh) selectJob(fresh);
		} catch (e: any) {
			error = e.message || 'Upload error';
		} finally {
			uploading = false;
			if (fileInput) fileInput.value = '';
		}
	}

	function putWithProgress(url: string, file: File): Promise<void> {
		// XHR instead of fetch: upload progress events for big videos.
		return new Promise((resolve, reject) => {
			const xhr = new XMLHttpRequest();
			xhr.open('PUT', url);
			xhr.setRequestHeader('Content-Type', file.type);
			const token = getToken();
			if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);
			xhr.upload.onprogress = (e) => {
				if (e.lengthComputable) uploadPct = Math.round((e.loaded / e.total) * 100);
			};
			xhr.onload = () =>
				xhr.status >= 200 && xhr.status < 300
					? resolve()
					: reject(new Error(`Storage upload failed (${xhr.status})`));
			xhr.onerror = () => reject(new Error('Storage upload network error'));
			xhr.send(file);
		});
	}

	// --- Configure / render ---------------------------------------------------

	function applyHighlight() {
		const hl = selected?.transcript?.highlight;
		if (hl) { trimStart = hl.start; trimEnd = hl.end; }
	}

	async function render() {
		if (!selected) return;
		error = ''; success = '';
		if (trimEnd <= trimStart) { error = $t('reels.errTrim'); return; }
		rendering = true;
		try {
			const body: Record<string, any> = { hook_text: hookText, layout, caption_theme: { preset: presetId } };
			// Only send a trim when the user actually narrowed the range.
			const dur = selected.duration_sec ?? 0;
			if (trimStart > 0) body.trim_start_sec = trimStart;
			if (dur && trimEnd < dur) body.trim_end_sec = trimEnd;
			const res = await apiFetch(`/api/reels/${selected.id}/configure`, {
				method: 'POST',
				body: JSON.stringify(body)
			});
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Render error'; return; }
			await refresh();
		} catch (e: any) {
			error = e.message || 'Render error';
		} finally {
			rendering = false;
		}
	}

	async function toPost() {
		if (!selected) return;
		error = ''; success = '';
		if (!accountId) { error = $t('reels.errNoAccount'); return; }
		sendingToPost = true;
		try {
			const res = await apiFetch(`/api/reels/${selected.id}/to-post`, {
				method: 'POST',
				body: JSON.stringify({ account_id: accountId, platform: 'telegram' })
			});
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Error'; return; }
			success = $t('reels.sentToPost');
			goto('/drafts');
		} catch (e: any) {
			error = e.message || 'Error';
		} finally {
			sendingToPost = false;
		}
	}

	// --- Presentation helpers --------------------------------------------------

	function fmtTime(s: number | null | undefined): string {
		if (s == null) return '—';
		const m = Math.floor(s / 60);
		const sec = Math.floor(s % 60);
		return `${m}:${sec.toString().padStart(2, '0')}`;
	}

	const STATUS_STEPS = ['uploaded', 'transcribing', 'range', 'render_queued', 'rendering', 'done'];

	function statusLabel(s: string): string {
		return $t(`reels.status.${s}`) || s;
	}

	function statusColor(s: string): string {
		if (s === 'done') return 'bg-emerald-600/20 text-emerald-400';
		if (s === 'failed') return 'bg-red-600/20 text-red-400';
		if (['transcribing', 'rendering', 'render_queued'].includes(s))
			return 'bg-violet-600/20 text-violet-300 animate-pulse';
		return 'bg-gray-700 text-gray-300';
	}
</script>

<svelte:head>
	<title>{$t('reels.title')} — VYUD Publisher</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-4 py-8">
	<div class="mb-6">
		<h1 class="text-2xl font-bold text-gray-100">🎬 {$t('reels.title')}</h1>
		<p class="text-sm text-gray-400 mt-1">{$t('reels.subtitle')}</p>
	</div>

	{#if error}<div class="mb-4 px-4 py-3 rounded-xl bg-red-600/10 border border-red-600/30 text-sm text-red-400">{error}</div>{/if}
	{#if success}<div class="mb-4 px-4 py-3 rounded-xl bg-emerald-600/10 border border-emerald-600/30 text-sm text-emerald-400">{success}</div>{/if}

	<!-- Dropzone -->
	<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 mb-6">
		<div class="flex gap-2 mb-4">
			<button on:click={() => (sourceType = 'screen_recording')}
				class="px-4 py-2 rounded-xl text-sm font-medium transition-colors {sourceType === 'screen_recording' ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}"
			>🖥 {$t('reels.screenRecording')}</button>
			<button on:click={() => (sourceType = 'long_video')}
				class="px-4 py-2 rounded-xl text-sm font-medium transition-colors {sourceType === 'long_video' ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}"
			>🎥 {$t('reels.longVideo')}</button>
		</div>

		<div
			role="button"
			tabindex="0"
			class="border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-colors {dragOver ? 'border-violet-500 bg-violet-600/5' : 'border-gray-700 hover:border-gray-500'}"
			on:click={() => fileInput.click()}
			on:keydown={(e) => e.key === 'Enter' && fileInput.click()}
			on:dragover|preventDefault={() => (dragOver = true)}
			on:dragleave={() => (dragOver = false)}
			on:drop={onDrop}
		>
			{#if uploading}
				<div class="text-gray-300 text-sm mb-3">{$t('reels.uploading')} {uploadPct}%</div>
				<div class="w-full max-w-md mx-auto h-2 bg-gray-800 rounded-full overflow-hidden">
					<div class="h-full bg-violet-600 transition-all" style="width: {uploadPct}%"></div>
				</div>
			{:else}
				<div class="text-4xl mb-2">📤</div>
				<div class="text-gray-200 font-medium">{$t('reels.dropHere')}</div>
				<div class="text-gray-500 text-sm mt-1">{$t('reels.dropHint')}</div>
			{/if}
		</div>
		<input bind:this={fileInput} type="file" accept="video/mp4,video/quicktime,video/webm,video/x-matroska" class="hidden" on:change={onFilePick} />
	</div>

	<!-- Selected job workspace -->
	{#if selected}
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 mb-6">
			<div class="flex items-center justify-between mb-4">
				<h2 class="text-lg font-semibold text-gray-100">{$t('reels.job')} · {fmtTime(selected.duration_sec)}{#if selected.language} · {selected.language.toUpperCase()}{/if}</h2>
				<span class="px-3 py-1 rounded-full text-xs font-medium {statusColor(selected.status)}">{statusLabel(selected.status)}</span>
			</div>

			<!-- Progress strip while the worker is busy -->
			{#if ACTIVE.includes(selected.status)}
				<div class="flex items-center gap-1 mb-4">
					{#each STATUS_STEPS as step, i}
						<div class="h-1.5 flex-1 rounded-full {STATUS_STEPS.indexOf(selected.status) >= i ? 'bg-violet-600' : 'bg-gray-800'}"></div>
					{/each}
				</div>
				<p class="text-sm text-gray-400">{$t('reels.processingHint')}</p>
			{/if}

			{#if selected.status === 'failed'}
				<div class="mb-4 px-4 py-3 rounded-xl bg-red-600/10 border border-red-600/30 text-sm text-red-400">
					{selected.error || 'Render failed'}
				</div>
			{/if}

			{#if isConfigurable(selected)}
				<div class="grid md:grid-cols-2 gap-6">
					<!-- Preview -->
					<div>
						{#if selected.status === 'done' && selected.output_url}
							<video src={selected.output_url} controls playsinline class="w-full max-h-[480px] rounded-xl bg-black mx-auto" style="aspect-ratio: 9/16; max-width: 270px;" poster={selected.thumbnail_url || undefined}>
								<track kind="captions" />
							</video>
						{:else if selected.source_public_url}
							<video src={selected.source_public_url} controls playsinline class="w-full rounded-xl bg-black"><track kind="captions" /></video>
						{/if}
					</div>

					<!-- Config -->
					<div class="flex flex-col gap-4">
						{#if selected.source_type === 'long_video' && selected.duration_sec}
							<div>
								<label class="block text-sm text-gray-400 mb-2" for="trim-start">
									{$t('reels.range')}: {fmtTime(trimStart)} – {fmtTime(trimEnd)}
								</label>
								<input id="trim-start" type="range" min="0" max={selected.duration_sec} step="0.5" bind:value={trimStart} class="w-full accent-violet-600" />
								<input type="range" min="0" max={selected.duration_sec} step="0.5" bind:value={trimEnd} class="w-full accent-violet-600" />
								{#if selected.transcript?.highlight}
									<button on:click={applyHighlight} class="mt-2 px-3 py-1.5 rounded-lg text-xs bg-blue-600/20 text-blue-300 hover:bg-blue-600/30 transition-colors">
										⚡ {$t('reels.highlight')}: {fmtTime(selected.transcript.highlight.start)} – {fmtTime(selected.transcript.highlight.end)}
									</button>
								{/if}
							</div>
						{/if}

						<div>
							<label class="block text-sm text-gray-400 mb-2" for="hook-text">{$t('reels.hook')}</label>
							<input id="hook-text" type="text" bind:value={hookText} maxlength="200" placeholder={$t('reels.hookPlaceholder')}
								class="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
						</div>

						<div>
							<span class="block text-sm text-gray-400 mb-2">{$t('reels.layout')}</span>
							<div class="flex gap-2">
								<button on:click={() => (layout = 'blur_pad')}
									class="px-4 py-2 rounded-xl text-sm font-medium transition-colors {layout === 'blur_pad' ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}"
								>{$t('reels.layoutBlur')}</button>
								<button on:click={() => (layout = 'crop')}
									class="px-4 py-2 rounded-xl text-sm font-medium transition-colors {layout === 'crop' ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}"
								>{$t('reels.layoutCrop')}</button>
							</div>
						</div>

						{#if presets.length > 0}
							<div>
								<span class="block text-sm text-gray-400 mb-2">{$t('reels.theme')}</span>
								<div class="flex flex-wrap gap-2">
									{#each presets as pr}
										<button on:click={() => (presetId = pr.id)}
											class="flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-medium transition-colors {presetId === pr.id ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}">
											<span class="w-3.5 h-3.5 rounded-full border border-black/30" style="background: {pr.theme.active_color}"></span>
											{pr.labels[$lang] || pr.id}
										</button>
									{/each}
								</div>
							</div>
						{/if}

						<div class="flex flex-wrap gap-3 mt-2">
							<button on:click={render} disabled={rendering}
								class="px-5 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-white text-sm font-semibold transition-colors">
								{selected.status === 'done' ? '🔁 ' + $t('reels.rerender') : '🎬 ' + $t('reels.build')}
							</button>
							{#if selected.status === 'done' && selected.output_url}
								<a href={selected.output_url} download class="px-5 py-2.5 rounded-xl bg-gray-800 hover:bg-gray-700 text-gray-200 text-sm font-semibold transition-colors">
									⬇️ {$t('reels.download')}
								</a>
								{#if tgAccounts.length > 0}
									<select bind:value={accountId} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
										<option value="">{$t('reels.chooseChannel')}</option>
										{#each tgAccounts as acc}<option value={acc.id}>{acc.name}</option>{/each}
									</select>
									<button on:click={toPost} disabled={sendingToPost || !accountId}
										class="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-semibold transition-colors">
										📮 {$t('reels.toPost')}
									</button>
								{:else}
									<span class="px-4 py-2.5 text-sm text-gray-500">{$t('reels.noTgAccounts')}</span>
								{/if}
							{/if}
						</div>
					</div>
				</div>
			{/if}
		</div>
	{/if}

	<!-- Job history -->
	{#if jobs.length > 0}
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
			<h2 class="text-lg font-semibold text-gray-100 mb-4">{$t('reels.history')}</h2>
			<div class="flex flex-col gap-2">
				{#each jobs as j}
					<button on:click={() => selectJob(j)}
						class="flex items-center gap-4 px-4 py-3 rounded-xl text-left transition-colors {selected?.id === j.id ? 'bg-gray-800 ring-1 ring-violet-600/50' : 'bg-gray-800/40 hover:bg-gray-800'}">
						{#if j.thumbnail_url}
							<img src={j.thumbnail_url} alt="" class="w-9 h-16 object-cover rounded-md bg-black shrink-0" />
						{:else}
							<div class="w-9 h-16 rounded-md bg-gray-800 flex items-center justify-center text-lg shrink-0">🎬</div>
						{/if}
						<div class="flex-1 min-w-0">
							<div class="text-sm text-gray-200 truncate">
								{j.hook_text || (j.source_type === 'screen_recording' ? $t('reels.screenRecording') : $t('reels.longVideo'))}
							</div>
							<div class="text-xs text-gray-500 mt-0.5">{new Date(j.created_at).toLocaleString()} · {fmtTime(j.duration_sec)}</div>
						</div>
						<span class="px-2.5 py-1 rounded-full text-xs font-medium shrink-0 {statusColor(j.status)}">{statusLabel(j.status)}</span>
					</button>
				{/each}
			</div>
		</div>
	{/if}
</div>

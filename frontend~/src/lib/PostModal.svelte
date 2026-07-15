<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { apiFetch } from '$lib/api';
	import { t } from '$lib/i18n';

	type ModalPost = {
		id: string;
		content: string;
		platform: string;
		status: string;
		scheduled_at: string | null;
		account_id?: string | null;
		image_url?: string | null;
	};
	type Account = { id: string; name: string; platform: string };

	export let post: ModalPost;
	export let accounts: Account[] = [];

	const dispatch = createEventDispatcher<{ close: void; changed: void }>();

	const PLATFORM_COLORS: Record<string, string> = {
		telegram: 'bg-blue-500',
		linkedin: 'bg-blue-700',
		vk: 'bg-blue-400',
		x: 'bg-gray-900'
	};

	// Local editable copies — never mutate the prop directly.
	let content = post.content ?? '';
	let schedule = toLocalInput(post.scheduled_at);
	let imageUrl = post.image_url ?? '';
	let imagePreview = post.image_url ?? '';

	let busy = false;
	let uploadingImage = false;
	let generatingImage = false;
	let imagePrompt = '';
	let error = '';
	let confirmDelete = false;
	let fileInput: HTMLInputElement;

	$: editable = post.status === 'draft' || post.status === 'scheduled';
	$: accountName = accounts.find((a) => a.id === post.account_id)?.name ?? '—';
	$: originalSchedule = toLocalInput(post.scheduled_at);
	$: contentChanged = content !== (post.content ?? '');
	$: scheduleChanged = schedule !== originalSchedule;
	$: imageChanged = imageUrl !== (post.image_url ?? '');
	// A draft only becomes "scheduled" once a schedule date is set here; an
	// already-scheduled post stays scheduled through any edit. Mirrors the
	// backend's _require_instagram_image() so the modal can't offer a save
	// path the API would reject with 400 — see routers/posts.py.
	$: resultingStatus = post.status === 'draft' && scheduleChanged && schedule ? 'scheduled' : post.status;
	$: instagramNeedsImage = post.platform === 'instagram' && resultingStatus === 'scheduled' && !imageUrl;

	function toLocalInput(iso: string | null | undefined): string {
		if (!iso) return '';
		const d = new Date(iso);
		const pad = (n: number) => String(n).padStart(2, '0');
		return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
	}

	async function readError(res: Response): Promise<string> {
		try {
			const body = await res.json();
			const detail = body?.detail;
			if (typeof detail === 'string') return detail;
			if (detail && typeof detail === 'object') return detail.error || JSON.stringify(detail);
		} catch {
			/* non-JSON body */
		}
		return `HTTP ${res.status}`;
	}

	async function run(fn: () => Promise<Response>, opts: { closeOnDone?: boolean } = {}) {
		busy = true;
		error = '';
		try {
			const res = await fn();
			if (!res.ok) {
				error = await readError(res);
				return null;
			}
			const data = res.status === 204 ? null : await res.json().catch(() => null);
			dispatch('changed');
			if (opts.closeOnDone !== false) dispatch('close');
			return data;
		} catch (e: any) {
			error = e?.message || 'Network error';
			return null;
		} finally {
			busy = false;
		}
	}

	async function save() {
		// Send only what changed, so an unchanged (possibly already-overdue)
		// scheduled_at is never re-validated as a "past" time.
		const body: Record<string, unknown> = {};
		if (contentChanged) body.content = content;
		if (scheduleChanged && schedule) {
			body.scheduled_at = new Date(schedule).toISOString();
			// Scheduling a draft for the first time moves it into the queue.
			if (post.status === 'draft') body.status = 'scheduled';
		}
		// PATCH can't null a field (backend excludes None), so an explicit
		// removal is sent as '' rather than omitted.
		if (imageChanged) body.image_url = imageUrl;
		if (Object.keys(body).length === 0) {
			dispatch('close');
			return;
		}
		await run(() =>
			apiFetch(`/api/posts/${post.id}`, { method: 'PATCH', body: JSON.stringify(body) })
		);
	}

	async function publishNow() {
		const data = await run(
			() => apiFetch(`/api/posts/${post.id}/publish`, { method: 'POST' }),
			{ closeOnDone: false }
		);
		if (data?.status === 'failed') {
			error = $t('modal.publishFailed');
			dispatch('changed');
			return;
		}
		if (data) dispatch('close');
	}

	function toDraft() {
		return run(() => apiFetch(`/api/posts/${post.id}/draft`, { method: 'POST' }));
	}

	function remove() {
		return run(() => apiFetch(`/api/posts/${post.id}`, { method: 'DELETE' }));
	}

	async function handleFileSelect(e: Event) {
		const input = e.target as HTMLInputElement;
		const file = input.files?.[0];
		if (!file) return;

		imagePreview = URL.createObjectURL(file);
		uploadingImage = true;
		error = '';
		try {
			const form = new FormData();
			form.append('file', file);
			const res = await apiFetch('/api/media/upload', { method: 'POST', body: form });
			const data = await res.json().catch(() => ({}));
			if (!res.ok) {
				error = (typeof data.detail === 'string' && data.detail) || 'Upload error';
				imagePreview = imageUrl;
				return;
			}
			imageUrl = data.url;
			imagePreview = data.url;
		} catch (e: any) {
			error = e?.message || 'Network error';
			imagePreview = imageUrl;
		} finally {
			uploadingImage = false;
		}
	}

	async function generateImage() {
		if (!content.trim() && !imagePrompt.trim()) {
			error = $t('modal.content');
			return;
		}
		generatingImage = true;
		error = '';
		try {
			const res = await apiFetch('/api/ai/generate-image', {
				method: 'POST',
				body: JSON.stringify({
					prompt: imagePrompt.trim() || content,
					platform: post.platform
				})
			});
			const data = await res.json().catch(() => ({}));
			if (!res.ok) {
				error = (typeof data.detail === 'string' && data.detail) || 'Generation error';
				return;
			}
			imageUrl = data.url;
			imagePreview = data.url;
		} catch (e: any) {
			error = e?.message || 'Network error';
		} finally {
			generatingImage = false;
		}
	}

	function removeImage() {
		imageUrl = '';
		imagePreview = '';
		if (fileInput) fileInput.value = '';
	}
</script>

<!-- Backdrop -->
<div
	class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
	on:click={() => dispatch('close')}
	on:keydown={(e) => e.key === 'Escape' && dispatch('close')}
	role="button"
	tabindex="-1"
>
	<!-- Panel -->
	<div
		class="w-full max-w-lg bg-gray-900 border border-gray-800 rounded-2xl p-6 shadow-xl"
		on:click|stopPropagation
		role="dialog"
		aria-modal="true"
		tabindex="0"
	>
		<div class="flex items-center justify-between mb-4">
			<div class="flex items-center gap-2">
				<span class="text-xs font-bold text-white px-1.5 py-0.5 rounded {PLATFORM_COLORS[post.platform] || 'bg-gray-600'}">
					{post.platform}
				</span>
				<span class="text-sm text-gray-400">{accountName}</span>
			</div>
			<button
				class="text-gray-500 hover:text-gray-200 transition-colors"
				on:click={() => dispatch('close')}
				aria-label={$t('modal.close')}
			>✕</button>
		</div>

		{#if !editable}
			<div class="text-sm text-gray-300 mb-3">
				{$t('modal.readonly')} <span class="text-gray-400">({post.status})</span>
			</div>
			<p class="text-sm text-gray-200 whitespace-pre-wrap">{post.content}</p>
		{:else}
			<!-- Content -->
			<label class="block text-xs text-gray-400 mb-1" for="pm-content">{$t('modal.content')}</label>
			<textarea
				id="pm-content"
				bind:value={content}
				rows="6"
				disabled={busy}
				class="w-full bg-gray-800 border border-gray-700 rounded-lg p-3 text-sm text-gray-100 focus:outline-none focus:ring-2 focus:ring-violet-500 resize-y"
			></textarea>
			<div class="text-right text-xs text-gray-500 mt-1">{content.length} {$t('modal.chars')}</div>

			<!-- Image -->
			<label class="block text-xs text-gray-400 mt-3 mb-1" for="pm-image-prompt">{$t('modal.image')}</label>
			{#if imagePreview}
				<div class="relative inline-block">
					<img src={imagePreview} alt="Preview" class="max-h-40 max-w-full object-contain rounded-lg border border-gray-700"/>
					<button on:click={removeImage}
						disabled={busy || uploadingImage || generatingImage}
						class="absolute -top-2 -right-2 w-6 h-6 bg-red-600 hover:bg-red-500 text-white rounded-full flex items-center justify-center text-xs font-bold shadow-lg transition-colors disabled:opacity-50">×</button>
					{#if uploadingImage || generatingImage}
						<div class="absolute inset-0 bg-gray-900/70 rounded-lg flex items-center justify-center">
							<span class="text-xs text-gray-300 animate-pulse">{$t('modal.generating')}</span>
						</div>
					{/if}
				</div>
			{:else}
				<input
					id="pm-image-prompt"
					type="text"
					bind:value={imagePrompt}
					disabled={busy || generatingImage}
					placeholder={$t('modal.imagePromptPlaceholder')}
					class="w-full bg-gray-800 border border-gray-700 rounded-lg p-2 text-sm text-gray-100 focus:outline-none focus:ring-2 focus:ring-violet-500 mb-2"
				/>
				<div class="flex gap-2 flex-wrap">
					<button
						class="bg-gray-800 hover:bg-gray-700 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-300 transition-colors disabled:opacity-50"
						on:click={generateImage}
						disabled={busy || generatingImage || uploadingImage}
					>{generatingImage ? $t('modal.generating') : $t('modal.generateImage')}</button>
					<label class="flex items-center gap-2 cursor-pointer bg-gray-800 hover:bg-gray-700 border border-gray-700 border-dashed rounded-lg px-3 py-2 text-xs text-gray-300 transition-colors">
						{$t('modal.uploadImage')}
						<input bind:this={fileInput} type="file" accept="image/jpeg,image/png,image/gif,image/webp" class="hidden" on:change={handleFileSelect} disabled={busy || uploadingImage}/>
					</label>
				</div>
			{/if}
			{#if instagramNeedsImage}
				<p class="text-xs text-amber-400 mt-2">{$t('modal.imageRequiredInstagram')}</p>
			{/if}

			<!-- Schedule -->
			<label class="block text-xs text-gray-400 mt-3 mb-1" for="pm-schedule">{$t('modal.schedule')}</label>
			<input
				id="pm-schedule"
				type="datetime-local"
				bind:value={schedule}
				disabled={busy}
				class="w-full bg-gray-800 border border-gray-700 rounded-lg p-2 text-sm text-gray-100 focus:outline-none focus:ring-2 focus:ring-violet-500"
			/>

			{#if error}
				<div class="mt-3 rounded-lg bg-red-500/10 border border-red-500/30 px-3 py-2 text-sm text-red-400">
					{error}
				</div>
			{/if}

			<!-- Actions -->
			{#if confirmDelete}
				<div class="mt-4 rounded-lg bg-red-500/10 border border-red-500/30 p-3">
					<p class="text-sm text-red-300 mb-3">{$t('modal.deleteConfirm')}</p>
					<div class="flex gap-2">
						<button
							class="flex-1 bg-red-600 hover:bg-red-500 text-white text-sm font-medium rounded-lg py-2 transition-colors disabled:opacity-50"
							on:click={remove}
							disabled={busy}
						>{$t('modal.deleteYes')}</button>
						<button
							class="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-200 text-sm rounded-lg py-2 transition-colors disabled:opacity-50"
							on:click={() => (confirmDelete = false)}
							disabled={busy}
						>{$t('modal.deleteCancel')}</button>
					</div>
				</div>
			{:else}
				<div class="mt-4 grid grid-cols-2 gap-2">
					<button
						class="bg-violet-600 hover:bg-violet-500 text-white text-sm font-medium rounded-lg py-2 transition-colors disabled:opacity-50"
						on:click={save}
						disabled={busy || uploadingImage || generatingImage || instagramNeedsImage || (!contentChanged && !scheduleChanged && !imageChanged)}
					>{$t('modal.save')}</button>
					<button
						class="bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium rounded-lg py-2 transition-colors disabled:opacity-50"
						on:click={publishNow}
						disabled={busy || uploadingImage || generatingImage || (post.platform === 'instagram' && !imageUrl)}
					>{$t('modal.publishNow')}</button>
					{#if post.status === 'scheduled'}
						<button
							class="bg-gray-800 hover:bg-gray-700 text-gray-200 text-sm rounded-lg py-2 transition-colors disabled:opacity-50"
							on:click={toDraft}
							disabled={busy}
						>{$t('modal.toDraft')}</button>
					{/if}
					<button
						class="bg-gray-800 hover:bg-gray-700 text-red-400 text-sm rounded-lg py-2 transition-colors disabled:opacity-50 {post.status === 'scheduled' ? '' : 'col-start-2'}"
						on:click={() => (confirmDelete = true)}
						disabled={busy}
					>{$t('modal.delete')}</button>
				</div>
			{/if}
		{/if}
	</div>
</div>

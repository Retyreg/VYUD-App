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

	let busy = false;
	let error = '';
	let confirmDelete = false;

	$: editable = post.status === 'draft' || post.status === 'scheduled';
	$: accountName = accounts.find((a) => a.id === post.account_id)?.name ?? '—';
	$: originalSchedule = toLocalInput(post.scheduled_at);
	$: contentChanged = content !== (post.content ?? '');
	$: scheduleChanged = schedule !== originalSchedule;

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
						disabled={busy || (!contentChanged && !scheduleChanged)}
					>{$t('modal.save')}</button>
					<button
						class="bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium rounded-lg py-2 transition-colors disabled:opacity-50"
						on:click={publishNow}
						disabled={busy}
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

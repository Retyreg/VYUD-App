<script lang="ts">
	import { onMount } from 'svelte';
	import { apiFetch } from '$lib/api';
	import { t } from '$lib/i18n';

	type Model = { id: string; name: string; provider: string };
	type Account = { id: string; name: string; platform: string };
	type Prompt = { id: string; name: string; platform: string; content: string; type?: string; is_system?: boolean };
	type PlanItem = { day?: number; title?: string; content: string; suggested_time?: string; platform?: string };

	let models: Model[] = [];
	let accounts: Account[] = [];
	let prompts: Prompt[] = [];

	// Form fields
	let platform = 'telegram';
	let goal = 'share_insight';
	let topic = '';
	let context = '';
	let audienceSelect = 'широкая аудитория';
	let audienceCustom = '';
	let authorStyleId = '';
	let examples = '';
	let language = 'ru';

	// Advanced settings (collapsed by default)
	let showAdvanced = false;
	let selectedModel = '';
	let length = 'medium';
	let selectedPromptId = '';
	let selectedPromptTemplate = '';

	// Output state
	let publishAccountId = '';
	let scheduledAt = '';
	let generatedPost = '';
	let lastPromptId: string | null = null;
	let contentPlan: PlanItem[] = [];
	let loadingPost = false;
	let loadingPlan = false;
	let savingPlan = false;
	let publishing = false;
	let error = '';
	let successMsg = '';

	// Image
	let imageUrl = '';
	let imagePreview = '';
	let uploadingImage = false;
	let generatingImage = false;
	let fileInput: HTMLInputElement;

	const PLATFORMS = ['telegram', 'linkedin', 'vk'];

	const GOALS: Record<string, { value: string; label: string }[]> = {
		telegram: [
			{ value: 'build_audience',   label: 'Рост аудитории' },
			{ value: 'generate_leads',   label: 'Лидогенерация' },
			{ value: 'share_insight',    label: 'Поделиться экспертизой' },
			{ value: 'start_discussion', label: 'Запустить дискуссию' },
			{ value: 'content_plan',     label: 'Контент-план' },
		],
		linkedin: [
			{ value: 'build_audience',  label: 'Рост аудитории' },
			{ value: 'generate_leads',  label: 'Лидогенерация' },
			{ value: 'share_insight',   label: 'Поделиться экспертизой' },
			{ value: 'content_plan',    label: 'Контент-план' },
		],
		vk: [
			{ value: 'build_audience',  label: 'Рост аудитории' },
			{ value: 'generate_leads',  label: 'Лидогенерация' },
			{ value: 'share_insight',   label: 'Поделиться экспертизой' },
			{ value: 'entertain',       label: 'Развлечь' },
			{ value: 'content_plan',    label: 'Контент-план' },
		],
	};

	const AUDIENCE_PRESETS = [
		'фаундеры SMB', 'продакты', 'маркетологи', 'HR', 'инвесторы', 'широкая аудитория', 'Другое'
	];

	const LENGTH_OPTIONS = [
		{ value: 'short',  label: 'Короткий' },
		{ value: 'medium', label: 'Средний' },
		{ value: 'long',   label: 'Длинный' },
	];

	$: platformGoals = GOALS[platform] ?? GOALS['telegram'];
	$: {
		if (!platformGoals.find(g => g.value === goal)) {
			goal = platformGoals[0]?.value ?? 'share_insight';
		}
	}
	$: filteredAccounts = accounts.filter(a => a.platform === platform);
	$: authorStyles = prompts.filter(p => p.type === 'author_style');
	$: postTemplates = prompts.filter(p => p.type === 'post' && (p.platform === platform || p.platform === 'all' || !p.platform));
	$: audience = audienceSelect === 'Другое' ? audienceCustom : audienceSelect;
	$: isContentPlan = goal === 'content_plan';

	onMount(async () => {
		try {
			const [mRes, aRes, pRes] = await Promise.all([
				apiFetch('/api/ai/models'),
				apiFetch('/api/accounts/'),
				apiFetch('/api/prompts/'),
			]);
			if (mRes.ok) { models = await mRes.json(); if (models.length > 0) selectedModel = models[0].id; }
			if (aRes.ok) accounts = await aRes.json();
			if (pRes.ok) prompts = await pRes.json();
		} catch {}
	});

	$: if (selectedPromptId) {
		const p = postTemplates.find(x => x.id === selectedPromptId);
		selectedPromptTemplate = p ? p.content : '';
	} else {
		selectedPromptTemplate = '';
	}

	function removeImage() {
		imageUrl = '';
		imagePreview = '';
		if (fileInput) fileInput.value = '';
	}

	async function handleFileSelect(e: Event) {
		const input = e.target as HTMLInputElement;
		const file = input.files?.[0];
		if (!file) return;
		imagePreview = URL.createObjectURL(file);
		uploadingImage = true; error = '';
		try {
			const form = new FormData();
			form.append('file', file);
			const res = await apiFetch('/api/media/upload', { method: 'POST', body: form });
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Upload failed'; imagePreview = ''; return; }
			imageUrl = data.url;
		} catch (e: any) { error = e.message || 'Upload error'; imagePreview = ''; }
		finally { uploadingImage = false; }
	}

	async function generateImage() {
		if (!generatedPost && !topic) { error = 'Сначала сгенерируйте пост или введите тему'; return; }
		generatingImage = true; error = '';
		try {
			const prompt = generatedPost ? generatedPost.slice(0, 300) : topic;
			const res = await apiFetch('/api/ai/generate-image', { method: 'POST', body: JSON.stringify({ prompt, platform }) });
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Image generation failed'; return; }
			imageUrl = data.url; imagePreview = data.url;
		} catch (e: any) { error = e.message || 'Error'; }
		finally { generatingImage = false; }
	}

	async function generatePost() {
		error = ''; successMsg = '';
		if (!topic.trim()) { error = 'Введи тему'; return; }
		loadingPost = true;
		try {
			const body: Record<string, any> = {
				topic, platform, language,
				model: selectedModel,
				length,
				goal,
				context: context || undefined,
				audience: audience || undefined,
				author_style_id: (authorStyleId && authorStyleId !== '__custom__') ? authorStyleId : undefined,
				examples: (authorStyleId === '__custom__' && examples) ? examples : undefined,
			};
			if (selectedPromptTemplate) body.prompt_template = selectedPromptTemplate;
			if (selectedPromptId) body.prompt_id = selectedPromptId;
			const res = await apiFetch('/api/ai/generate-post', { method: 'POST', body: JSON.stringify(body) });
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Ошибка генерации'; return; }
			generatedPost = data.content || data.post || JSON.stringify(data);
			lastPromptId = data.prompt_id ?? null;
		} catch (e: any) { error = e.message || 'Ошибка сети'; }
		finally { loadingPost = false; }
	}

	async function generatePlan() {
		error = ''; successMsg = '';
		if (!topic.trim()) { error = 'Введи тему'; return; }
		loadingPlan = true;
		try {
			const body: Record<string, any> = {
				topic, platform, language,
				model: selectedModel,
				goal,
				context: context || undefined,
				audience: audience || undefined,
				author_style_id: (authorStyleId && authorStyleId !== '__custom__') ? authorStyleId : undefined,
			};
			const res = await apiFetch('/api/ai/content-plan', { method: 'POST', body: JSON.stringify(body) });
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Ошибка'; return; }
			contentPlan = Array.isArray(data.plan) ? data.plan : Array.isArray(data) ? data : [];
		} catch (e: any) { error = e.message || 'Ошибка сети'; }
		finally { loadingPlan = false; }
	}

	async function savePostAsDraft() {
		if (!generatedPost) return;
		try {
			const body: Record<string, any> = { content: generatedPost, platform, status: 'draft' };
			if (imageUrl) body.image_url = imageUrl;
			if (lastPromptId) body.prompt_id = lastPromptId;
			const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify(body) });
			if (res.ok) successMsg = 'Сохранено как черновик';
			else { const d = await res.json(); error = d.detail || 'Error'; }
		} catch (e: any) { error = e.message; }
	}

	async function schedulePost() {
		if (!generatedPost || !scheduledAt) return;
		publishing = true;
		try {
			const body: Record<string, any> = { content: generatedPost, platform, status: 'scheduled', scheduled_at: new Date(scheduledAt).toISOString() };
			if (publishAccountId) body.account_id = publishAccountId;
			if (imageUrl) body.image_url = imageUrl;
			if (lastPromptId) body.prompt_id = lastPromptId;
			const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify(body) });
			if (res.ok) { successMsg = 'Запланировано'; scheduledAt = ''; }
			else { const d = await res.json(); error = d.detail || 'Error'; }
		} catch (e: any) { error = e.message; }
		finally { publishing = false; }
	}

	async function publishNow() {
		if (!generatedPost || !publishAccountId) return;
		publishing = true;
		try {
			const body: Record<string, any> = { content: generatedPost, platform, status: 'published', account_id: publishAccountId };
			if (imageUrl) body.image_url = imageUrl;
			if (lastPromptId) body.prompt_id = lastPromptId;
			const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify(body) });
			if (res.ok) successMsg = 'Опубликовано';
			else { const d = await res.json(); error = d.detail || 'Error'; }
		} catch (e: any) { error = e.message; }
		finally { publishing = false; }
	}

	async function savePlanAsDrafts() {
		if (contentPlan.length === 0) return;
		savingPlan = true; error = ''; successMsg = '';
		let saved = 0;
		const today = new Date();
		for (const item of contentPlan) {
			try {
				const dayOffset = (item.day || 1) - 1;
				const postDate = new Date(today);
				postDate.setDate(today.getDate() + dayOffset);
				if (item.suggested_time) {
					const [h, m] = item.suggested_time.split(':').map(Number);
					if (!isNaN(h)) postDate.setHours(h, m || 0, 0, 0);
				} else { postDate.setHours(10, 0, 0, 0); }
				const content = item.title ? `${item.title}\n\n${item.content}` : item.content;
				const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify({ content, platform: item.platform || platform, status: 'scheduled', scheduled_at: postDate.toISOString() }) });
				if (res.ok) saved++;
			} catch {}
		}
		savingPlan = false;
		successMsg = `Сохранено ${saved}/${contentPlan.length} постов`;
	}

	function usePlanItemAsTopic(item: PlanItem) {
		topic = item.title || item.content.slice(0, 80);
		generatedPost = '';
	}
</script>

<svelte:head><title>Генерация — VYUD Publisher</title></svelte:head>

<div class="max-w-screen-xl mx-auto px-4 py-8">
	<div class="mb-6">
		<h1 class="text-2xl font-bold text-gray-100">Генерация контента</h1>
		<p class="text-sm text-gray-400 mt-1">Заполни форму — AI напишет пост с учётом контекста и цели</p>
	</div>

	<div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
		<!-- Left panel: form -->
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-4 h-fit">

			<!-- 1. Platform -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">Платформа</label>
				<div class="flex gap-2">
					{#each PLATFORMS as p}
						<button on:click={() => platform = p}
							class="px-3 py-1.5 rounded-lg text-xs font-medium transition-colors {platform === p ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}"
						>{p}</button>
					{/each}
				</div>
			</div>

			<!-- 2. Goal -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">Цель поста</label>
				<select bind:value={goal} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					{#each platformGoals as g}<option value={g.value}>{g.label}</option>{/each}
				</select>
			</div>

			<!-- 3. Topic -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">Тема</label>
				<input type="text" bind:value={topic} placeholder="Как мы за неделю снизили churn с 12% до 6%"
					class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
			</div>

			<!-- 4. Context -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">Контекст и факты <span class="text-gray-600">(необязательно)</span></label>
				<textarea bind:value={context} rows="4" placeholder="Цифры, имена, ссылки, личный опыт. Чем больше фактуры — тем лучше пост"
					class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
			</div>

			<!-- 5. Audience -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">Аудитория <span class="text-gray-600">(необязательно)</span></label>
				<select bind:value={audienceSelect} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					{#each AUDIENCE_PRESETS as a}<option value={a}>{a}</option>{/each}
				</select>
				{#if audienceSelect === 'Другое'}
					<input type="text" bind:value={audienceCustom} placeholder="Опиши свою аудиторию"
						class="mt-2 w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
				{/if}
			</div>

			<!-- 6. Author style -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">Стиль автора <span class="text-gray-600">(необязательно)</span></label>
				<select bind:value={authorStyleId} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					<option value="">— Без стиля —</option>
					{#each authorStyles as s}<option value={s.id}>{s.name}</option>{/each}
					<option value="__custom__">Свой стиль</option>
				</select>
			</div>

			<!-- 7. Examples (only if custom style) -->
			{#if authorStyleId === '__custom__'}
				<div>
					<label class="block text-sm text-gray-400 mb-1">Ваши примеры постов <span class="text-gray-600">(few-shot)</span></label>
					<textarea bind:value={examples} rows="5" placeholder="Вставьте 1-3 своих поста. Модель скопирует ваш стиль."
						class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
				</div>
			{/if}

			<!-- 8. Language -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">Язык</label>
				<select bind:value={language} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					<option value="ru">Русский</option>
					<option value="en">English</option>
				</select>
			</div>

			<!-- 9. Advanced settings (collapsed) -->
			<div class="border border-gray-700 rounded-xl overflow-hidden">
				<button on:click={() => showAdvanced = !showAdvanced}
					class="w-full flex items-center justify-between px-4 py-3 text-sm text-gray-400 hover:text-gray-200 hover:bg-gray-800 transition-colors">
					<span>Расширенные настройки</span>
					<span class="text-xs">{showAdvanced ? '▲' : '▼'}</span>
				</button>
				{#if showAdvanced}
					<div class="px-4 pb-4 flex flex-col gap-3 border-t border-gray-700 pt-3">
						<div>
							<label class="block text-xs text-gray-500 mb-1">Модель AI</label>
							<select bind:value={selectedModel} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								{#each models as m}<option value={m.id}>{m.name} ({m.provider})</option>{/each}
							</select>
						</div>
						<div>
							<label class="block text-xs text-gray-500 mb-1">Длина поста</label>
							<select bind:value={length} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								{#each LENGTH_OPTIONS as l}<option value={l.value}>{l.label}</option>{/each}
							</select>
						</div>
						{#if postTemplates.length > 0}
						<div>
							<label class="block text-xs text-gray-500 mb-1">Шаблон промпта</label>
							<select bind:value={selectedPromptId} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								<option value="">— Стандартный —</option>
								{#each postTemplates as p}<option value={p.id}>{p.name}</option>{/each}
							</select>
						</div>
						{/if}
					</div>
				{/if}
			</div>

			{#if error}
				<div class="bg-red-900/40 border border-red-700 rounded-xl px-4 py-3 text-sm text-red-300">{error}</div>
			{/if}

			{#if isContentPlan}
				<button on:click={generatePlan} disabled={loadingPlan}
					class="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">
					{loadingPlan ? 'Генерирую план...' : 'Сгенерировать контент-план на 7 дней'}
				</button>
			{:else}
				<button on:click={generatePost} disabled={loadingPost}
					class="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">
					{loadingPost ? 'Генерирую...' : 'Сгенерировать пост'}
				</button>
			{/if}
		</div>

		<!-- Right panel: output -->
		<div class="flex flex-col gap-4">
			{#if successMsg}
				<div class="bg-green-900/40 border border-green-700 rounded-xl px-4 py-3 text-sm text-green-300">{successMsg}</div>
			{/if}

			{#if generatedPost}
				<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-4">
					<h2 class="font-semibold text-gray-100">Результат</h2>
					<textarea bind:value={generatedPost} rows="10"
						class="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-3 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
					<p class="text-right text-xs text-gray-500 -mt-2">{generatedPost.length} символов</p>

					<!-- Image -->
					<div>
						<label class="block text-sm text-gray-400 mb-2">Изображение</label>
						{#if imagePreview}
							<div class="relative mb-2">
								<img src={imagePreview} alt="preview" class="w-full max-h-48 object-cover rounded-xl" />
								<button on:click={removeImage} class="absolute top-2 right-2 bg-red-600 hover:bg-red-500 text-white rounded-full w-6 h-6 flex items-center justify-center text-xs">✕</button>
							</div>
						{/if}
						<div class="flex gap-2">
							<label class="flex-1 cursor-pointer">
								<input bind:this={fileInput} type="file" accept="image/*" class="hidden" on:change={handleFileSelect} />
								<span class="flex items-center justify-center gap-1 w-full bg-gray-700 hover:bg-gray-600 text-gray-300 text-xs font-medium rounded-xl py-2 transition-colors {uploadingImage ? 'opacity-60' : ''}">
									{uploadingImage ? 'Загрузка...' : '📎 Загрузить'}
								</span>
							</label>
							<button on:click={generateImage} disabled={generatingImage}
								class="flex-1 bg-purple-700 hover:bg-purple-600 disabled:opacity-60 text-white text-xs font-medium rounded-xl py-2 transition-colors">
								{generatingImage ? 'Генерация...' : '🎨 DALL-E'}
							</button>
						</div>
					</div>

					{#if filteredAccounts.length > 0}
						<div>
							<label class="block text-sm text-gray-400 mb-1">Аккаунт</label>
							<select bind:value={publishAccountId} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								<option value="">Выбрать аккаунт</option>
								{#each filteredAccounts as acc}<option value={acc.id}>{acc.name}</option>{/each}
							</select>
						</div>
					{/if}

					<div>
						<label class="block text-sm text-gray-400 mb-1">Запланировать на</label>
						<input type="datetime-local" bind:value={scheduledAt}
							class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"/>
					</div>

					<div class="flex gap-2 flex-wrap">
						<button on:click={savePostAsDraft} disabled={publishing}
							class="flex-1 bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-gray-100 font-semibold rounded-xl py-2.5 text-sm transition-colors">Черновик</button>
						<button on:click={schedulePost} disabled={publishing || !scheduledAt}
							class="flex-1 bg-blue-700 hover:bg-blue-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">Запланировать</button>
						<button on:click={publishNow} disabled={publishing || !publishAccountId}
							class="flex-1 bg-green-700 hover:bg-green-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{publishing ? '...' : 'Опубликовать'}</button>
					</div>
				</div>
			{/if}

			{#if contentPlan.length > 0}
				<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
					<div class="flex items-center justify-between mb-4">
						<h2 class="font-semibold text-gray-100">Контент-план ({contentPlan.length} постов)</h2>
						<button on:click={savePlanAsDrafts} disabled={savingPlan}
							class="text-xs bg-violet-600/20 text-violet-300 hover:bg-violet-600/40 disabled:opacity-60 px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">
							{savingPlan ? '...' : 'Сохранить всё'}
						</button>
					</div>
					<div class="flex flex-col gap-3 max-h-[500px] overflow-y-auto pr-1">
						{#each contentPlan as item, i}
							<div class="bg-gray-800 rounded-xl p-4">
								<div class="flex items-start justify-between gap-2 mb-2">
									<span class="text-xs font-medium text-violet-300">
										{item.day ? `День ${item.day}` : `#${i+1}`}
										{item.suggested_time ? `· ${item.suggested_time}` : ''}
									</span>
									<button on:click={() => usePlanItemAsTopic(item)}
										class="text-xs text-blue-400 hover:text-blue-300 shrink-0 transition-colors">Использовать тему</button>
								</div>
								{#if item.title}<p class="text-xs font-semibold text-gray-300 mb-1">{item.title}</p>{/if}
								<p class="text-sm text-gray-200 whitespace-pre-wrap">{item.content}</p>
							</div>
						{/each}
					</div>
				</div>
			{/if}

			{#if !generatedPost && contentPlan.length === 0}
				<div class="bg-gray-900 border border-gray-800 rounded-2xl p-12 text-center">
					<p class="text-4xl mb-3">🤖</p>
					<p class="text-gray-400 text-sm">Заполни форму слева и нажми «Сгенерировать»</p>
				</div>
			{/if}
		</div>
	</div>
</div>

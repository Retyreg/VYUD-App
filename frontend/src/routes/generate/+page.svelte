<script lang="ts">
	import { onMount } from 'svelte';
	import { apiFetch } from '$lib/api';
	import { lang, t } from '$lib/i18n';

	let L: any;
	$: L = $lang === 'ru'
		? {
			title: 'Генерация', h1: 'Генерация контента', sub: 'Заполни форму — AI напишет пост с учётом контекста и цели',
			error: 'Ошибка', genError: 'Ошибка генерации', networkErr: 'Ошибка сети', provider: 'провайдер', noCredits: 'Недостаточно кредитов — пополните баланс в разделе «Тарифы» или через @VyudPublisherBot',
			imageUploadFail: 'Не удалось загрузить изображение', imageGenFail: 'Не удалось сгенерировать изображение',
			genFirstOrTopic: 'Сначала сгенерируйте пост или введите тему', genFirst: 'Сначала сгенерируй пост',
			enterTopic: 'Введи тему', pickAccount: 'Выбери аккаунт для публикации', publishFail: 'Не удалось опубликовать',
			publishFailStatus: (st: string) => `Публикация не удалась (статус: ${st}). Подробности — в Черновиках.`,
			savedDraft: 'Сохранено как черновик', scheduledMsg: 'Запланировано', publishedMsg: 'Опубликовано',
			savedN: (a: number, b: number) => `Сохранено ${a}/${b} постов`, savedExpanded: (n: number) => `Сохранено ${n} развёрнутых постов на расписание`,
			expandedN: (a: number, b: number) => `Развёрнуто ${a}/${b}...`, expandedCount: (n: number) => `Развёрнуто ${n} постов`,
			fallback: (r: string, p: string) => `⚠️ ${r} недоступен — использовал ${p}`,
			fallback2: (r: string, p: string, m: string) => `⚠️ ${r} недоступен — использовал ${p} (${m})`,
			platform: 'Платформа', goal: 'Цель поста', topic: 'Тема', optional: 'необязательно', template: 'Шаблон', overridden: 'перекрыт вручную',
			topicPh: 'Как мы за неделю снизили churn с 12% до 6%', context: 'Контекст и факты',
			contextPh: 'Цифры, имена, ссылки, личный опыт. Чем больше фактуры — тем лучше пост',
			audience: 'Аудитория', audiencePh: 'Опиши свою аудиторию', style: 'Стиль автора', noStyle: '— Без стиля —', customStyle: '✏️ Свой стиль',
			examples: 'Ваши примеры постов', examplesPh: 'Вставьте 1-3 своих поста. Модель скопирует ваш стиль.',
			langLabel: 'Язык', ruLang: 'Русский', advanced: 'Расширенные настройки', modelLabel: 'Модель AI (400+ через OpenRouter)',
			modelSearch: 'Поиск: claude, gpt, llama, deepseek…', lengthLabel: 'Длина поста', promptOverride: 'Шаблон промпта (override)',
			auto: 'Авто', notSet: 'не выбран', result: 'Результат', chars: 'символов', refineTitle: 'Доработать', customRequest: '+ Свой запрос',
			refinePh: 'Например: убери последний абзац, добавь призыв к действию', apply: 'Применить', refining: '⏳ Дорабатываю...',
			image: 'Изображение', loading: 'Загрузка...', uploadBtn: '📎 Загрузить', genImgBusy: 'Генерация...', genImg: '🎨 Сгенерировать',
			account: 'Аккаунт', selectAccount: 'Выбрать аккаунт', scheduleOn: 'Запланировать на', draftBtn: 'Черновик',
			scheduleBtn: 'Запланировать', publishBtn: 'Опубликовать', genPlanBusy: 'Генерирую план...', genPlan: 'Сгенерировать контент-план на 7 дней',
			genBusy: 'Генерирую...', genPost: 'Сгенерировать пост', expandWeek: '🚀 Развернуть неделю', outlineToDrafts: 'Outline → черновики',
			planTitle: (n: number) => `Контент-план (${n} дней)`, saveExpandedN: (n: number) => `💾 Сохранить ${n} постов`, day: (n: number) => `День ${n}`, genItem: '📝 Сгенерировать', toForm: '✍️ В форму', expandedPost: 'Развёрнутый пост:',
			empty: 'Заполни форму слева и нажми «Сгенерировать»',
			refineShorter: '✂️ Короче', refineSharper: '🔥 Острее', refineNo_cliches: '✨ Без штампов', refineMore_concrete: '🎯 Больше конкретики', refineSofter: '🤝 Мягче', refineMore_emotional: '💬 Эмоциональнее',
			goal_build_audience: 'Рост аудитории', goal_generate_leads: 'Лидогенерация', goal_share_insight: 'Поделиться экспертизой', goal_start_discussion: 'Запустить дискуссию', goal_entertain: 'Развлечь', goal_content_plan: 'Контент-план',
			len_short: 'Короткий', len_medium: 'Средний', len_long: 'Длинный',
			aud_0: 'фаундеры SMB', aud_1: 'продакты', aud_2: 'маркетологи', aud_3: 'HR', aud_4: 'инвесторы', aud_5: 'широкая аудитория', aud_6: 'Другое'
		}
		: {
			title: 'Generate', h1: 'AI Content Generation', sub: 'Fill in the form — the AI writes the post with your context and goal in mind',
			error: 'Error', genError: 'Generation error', networkErr: 'Network error', provider: 'provider', noCredits: 'Not enough credits — top up in Pricing or via @VyudPublisherBot',
			imageUploadFail: 'Failed to upload the image', imageGenFail: 'Failed to generate the image',
			genFirstOrTopic: 'Generate a post first or enter a topic', genFirst: 'Generate a post first',
			enterTopic: 'Enter a topic', pickAccount: 'Pick an account to publish to', publishFail: 'Publishing failed',
			publishFailStatus: (st: string) => `Publishing failed (status: ${st}). See Drafts for details.`,
			savedDraft: 'Saved as draft', scheduledMsg: 'Scheduled', publishedMsg: 'Published',
			savedN: (a: number, b: number) => `Saved ${a}/${b} posts`, savedExpanded: (n: number) => `Saved ${n} expanded posts to the schedule`,
			expandedN: (a: number, b: number) => `Expanded ${a}/${b}...`, expandedCount: (n: number) => `Expanded ${n} posts`,
			fallback: (r: string, p: string) => `⚠️ ${r} unavailable — used ${p}`,
			fallback2: (r: string, p: string, m: string) => `⚠️ ${r} unavailable — used ${p} (${m})`,
			platform: 'Platform', goal: 'Post goal', topic: 'Topic', optional: 'optional', template: 'Template', overridden: 'overridden manually',
			topicPh: 'How we cut churn from 12% to 6% in a week', context: 'Context & facts',
			contextPh: 'Numbers, names, links, personal experience. The more facts, the better the post',
			audience: 'Audience', audiencePh: 'Describe your audience', style: 'Author style', noStyle: '— No style —', customStyle: '✏️ Custom style',
			examples: 'Your example posts', examplesPh: 'Paste 1-3 of your posts. The model will copy your style.',
			langLabel: 'Language', ruLang: 'Russian', advanced: 'Advanced settings', modelLabel: 'AI model (400+ via OpenRouter)',
			modelSearch: 'Search: claude, gpt, llama, deepseek…', lengthLabel: 'Post length', promptOverride: 'Prompt template (override)',
			auto: 'Auto', notSet: 'not set', result: 'Result', chars: 'characters', refineTitle: 'Refine', customRequest: '+ Custom request',
			refinePh: 'e.g. drop the last paragraph, add a call to action', apply: 'Apply', refining: '⏳ Refining...',
			image: 'Image', loading: 'Loading...', uploadBtn: '📎 Upload', genImgBusy: 'Generating...', genImg: '🎨 Generate',
			account: 'Account', selectAccount: 'Select account', scheduleOn: 'Schedule for', draftBtn: 'Draft',
			scheduleBtn: 'Schedule', publishBtn: 'Publish', genPlanBusy: 'Generating plan...', genPlan: 'Generate a 7-day content plan',
			genBusy: 'Generating...', genPost: 'Generate post', expandWeek: '🚀 Expand the week', outlineToDrafts: 'Outline → drafts',
			planTitle: (n: number) => `Content plan (${n} days)`, saveExpandedN: (n: number) => `💾 Save ${n} posts`, day: (n: number) => `Day ${n}`, genItem: '📝 Generate', toForm: '✍️ To form', expandedPost: 'Expanded post:',
			empty: 'Fill in the form on the left and click Generate',
			refineShorter: '✂️ Shorter', refineSharper: '🔥 Sharper', refineNo_cliches: '✨ No clichés', refineMore_concrete: '🎯 More concrete', refineSofter: '🤝 Softer', refineMore_emotional: '💬 More emotional',
			goal_build_audience: 'Grow audience', goal_generate_leads: 'Generate leads', goal_share_insight: 'Share expertise', goal_start_discussion: 'Start a discussion', goal_entertain: 'Entertain', goal_content_plan: 'Content plan',
			len_short: 'Short', len_medium: 'Medium', len_long: 'Long',
			aud_0: 'SMB founders', aud_1: 'Product managers', aud_2: 'Marketers', aud_3: 'HR', aud_4: 'Investors', aud_5: 'General audience', aud_6: 'Other'
		};
	import { trackEvent } from '$lib/analytics';

	type Model = { id: string; name: string; provider: string };
	type Account = { id: string; name: string; platform: string };
	type Prompt = { id: string; name: string; type?: string; platform: string; goal?: string; content: string; is_system?: boolean; is_default?: boolean };
	type PlanItem = {
		day?: number; weekday?: string; format?: string;
		topic?: string; hook?: string; outline?: string[];
		cta?: string; hashtags?: string[];
		// legacy fields (fallback)
		title?: string; content?: string; suggested_time?: string;
	};

	let models: Model[] = [];
	let modelQuery = '';
	$: filteredModels = (modelQuery
		? models.filter((m) => (m.name + ' ' + m.id).toLowerCase().includes(modelQuery.toLowerCase()))
		: models).slice(0, 120);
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
	let manualPromptId = '';   // manual override from Advanced

	// Auto-selected system prompt (derived reactively)
	let autoPromptTemplate = '';
	let autoPromptName = '';
	let autoPromptId: string | null = null;

	// Output state
	let publishAccountId = '';
	let scheduledAt = '';
	let generatedPost = '';
	let lastPromptId: string | null = null;
	let postHistory: string[] = [];   // PR13: refinement history (max 3)
	let refining: boolean = false;
	let customRefineInstruction: string = '';
	let showCustomRefine: boolean = false;

	const REFINE_PRESETS = [
		{ key: 'shorter' },
		{ key: 'sharper' },
		{ key: 'no_cliches' },
		{ key: 'more_concrete' },
		{ key: 'softer' },
		{ key: 'more_emotional' },
	];

	async function refinePost(instruction: string) {
		if (!generatedPost.trim()) return;
		refining = true; error = ''; successMsg = '';
		try {
			postHistory = [generatedPost, ...postHistory].slice(0, 3);
			const res = await apiFetch('/api/ai/refine-post', {
				method: 'POST',
				body: JSON.stringify({
					current_text: generatedPost,
					instruction,
					platform,
					language,
					model: selectedModel,
				}),
			});
			const data = await res.json();
			if (!res.ok) { error = detailToText(data, L.error); postHistory = postHistory.slice(1); return; }
			generatedPost = data.content;
			if (data.fallback_used) {
				successMsg = L.fallback(data.fallback_reason?.split(':')[0] || L.provider, data.provider_used);
			}
		} catch (e: any) { error = e.message; postHistory = postHistory.slice(1); }
		refining = false;
	}

	function undoRefine(idx: number) {
		const version = postHistory[idx];
		if (!version) return;
		postHistory = [generatedPost, ...postHistory].slice(0, 3);
		generatedPost = version;
		postHistory = postHistory.filter((_, i) => i !== idx + 1);
	}

	function submitCustomRefine() {
		if (!customRefineInstruction.trim()) return;
		refinePost(customRefineInstruction.trim());
		customRefineInstruction = '';
		showCustomRefine = false;
	}
	let contentPlan: PlanItem[] = [];
	let loadingPost = false;
	let loadingPlan = false;
	let savingPlan = false;
	let expandingItemDay: number | null = null;
	let expandingAll: boolean = false;
	let expandedPosts: Record<number, string> = {};
	let publishing = false;
	let error = '';

	// FastAPI returns `detail` as a string for simple errors and as an object
	// (validation issues, 402 insufficient_credits payload) otherwise — never
	// render raw objects as "[object Object]".
	function detailToText(data: any, fallback: string): string {
		const d = data?.detail;
		if (!d) return fallback;
		if (typeof d === 'string') return d;
		if (Array.isArray(d)) {
			const msgs = d.map((item) => {
				const loc = Array.isArray(item?.loc) ? item.loc.filter((p: any) => p !== 'body').join('.') : '';
				return loc ? `${loc}: ${item?.msg ?? ''}` : (item?.msg ?? JSON.stringify(item));
			});
			return msgs.join('; ') || fallback;
		}
		if (typeof d === 'object') {
			if (d.error === 'insufficient_credits') {
				return L.noCredits;
			}
			return d.message || d.msg || d.error || JSON.stringify(d);
		}
		return String(d) || fallback;
	}

	let successMsg = '';

	// Image
	let imageUrl = '';
	let imagePreview = '';
	let uploadingImage = false;
	let generatingImage = false;
	let fileInput: HTMLInputElement;
	const PLATFORMS = ['telegram', 'linkedin', 'vk', 'instagram', 'x', 'ok', 'blog'];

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
		instagram: [
			{ value: 'build_audience',  label: 'Рост аудитории' },
			{ value: 'share_insight',   label: 'Поделиться экспертизой' },
			{ value: 'entertain',       label: 'Развлечь' },
			{ value: 'content_plan',    label: 'Контент-план' },
		],
		ok: [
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

	// Author styles from DB
	$: authorStyles = prompts.filter(p => p.type === 'author_style');
	$: selectedAuthorStyle = authorStyles.find(s => s.id === authorStyleId);

	// Post templates for manual override
	$: postTemplates = prompts.filter(
		p => p.type === 'post' && (p.platform === platform || p.platform === 'all' || !p.platform)
	);

	$: audience = audienceSelect === 'Другое' ? audienceCustom : audienceSelect;
	$: isContentPlan = goal === 'content_plan';

	// Auto-select system prompt by platform × goal
	$: {
		const exactMatch = prompts.find(
			p => p.is_system && p.type === 'post' && p.platform === platform && p.goal === goal
		);
		const fallback = prompts.find(
			p => p.is_system && p.type === 'post' && p.platform === 'all' && p.goal === goal
		);
		const matched = exactMatch ?? fallback ?? null;
		autoPromptId = matched?.id ?? null;
		autoPromptName = matched ? matched.name : '';
		autoPromptTemplate = matched ? matched.content : '';
	}

	// Manual override takes precedence over auto
	$: activePromptTemplate = manualPromptId
		? (postTemplates.find(p => p.id === manualPromptId)?.content ?? autoPromptTemplate)
		: autoPromptTemplate;

	onMount(async () => {
		try {
			const [mRes, aRes, pRes] = await Promise.all([
				apiFetch('/api/ai/models'),
				apiFetch('/api/accounts/'),
				apiFetch('/api/prompts/'),
			]);
			if (mRes.ok) {
				models = await mRes.json();
				const preferred = models.find((x) => x.id === 'nvidia/nemotron-3.5-super-vl:free');
				const free = preferred || models.find((x) => x.free);
				selectedModel = (free || models[0]).id;
			}
			if (aRes.ok) accounts = await aRes.json();
			if (pRes.ok) prompts = await pRes.json();
		} catch {}
	});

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
			if (!res.ok) { error = (typeof data.detail === 'string' && data.detail) || L.imageUploadFail; imagePreview = ''; return; }
			imageUrl = data.url;
		} catch (e: any) { error = e.message || 'Upload error'; imagePreview = ''; }
		finally { uploadingImage = false; }
	}

	async function generateImage() {
		if (!generatedPost && !topic) { error = L.genFirstOrTopic; return; }
		generatingImage = true; error = '';
		try {
			const prompt = generatedPost ? generatedPost.slice(0, 300) : topic;
			const res = await apiFetch('/api/ai/generate-image', { method: 'POST', body: JSON.stringify({ prompt, platform }) });
			const data = await res.json();
			if (!res.ok) { error = (typeof data.detail === 'string' && data.detail) || L.imageGenFail; return; }
			imageUrl = data.url; imagePreview = data.url;
		} catch (e: any) { error = e.message || 'Error'; }
		finally { generatingImage = false; }
	}

	async function generatePost() {
		error = ''; successMsg = '';
		if (!topic.trim()) { error = L.enterTopic; return; }
		trackEvent('ai_generate', { type: 'post', platform });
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
			if (activePromptTemplate) body.prompt_template = activePromptTemplate;
			if (manualPromptId) body.prompt_id = manualPromptId;
			else if (autoPromptId) body.prompt_id = autoPromptId;
			const res = await apiFetch('/api/ai/generate-post', { method: 'POST', body: JSON.stringify(body) });
			const data = await res.json();
			if (!res.ok) { error = detailToText(data, L.genError); return; }
			generatedPost = data.content || data.post || JSON.stringify(data);
			lastPromptId = data.prompt_id ?? null;
			if (data.fallback_used && data.fallback_reason) {
				successMsg = L.fallback2(data.fallback_reason.split(":")[0].trim(), data.provider_used, data.model_used);
			}
		} catch (e: any) { error = e.message || L.networkErr; }
		finally { loadingPost = false; }
	}

	async function generatePlan() {
		error = ''; successMsg = '';
		if (!topic.trim()) { error = L.enterTopic; return; }
		trackEvent('ai_generate', { type: 'plan', platform });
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
			if (!res.ok) { error = detailToText(data, L.error); return; }
			contentPlan = Array.isArray(data.plan) ? data.plan : Array.isArray(data) ? data : [];
		} catch (e: any) { error = e.message || L.networkErr; }
		finally { loadingPlan = false; }
	}

	async function savePostAsDraft() {
		if (!generatedPost) return;
		try {
			const body: Record<string, any> = { content: generatedPost, platform, status: 'draft' };
			if (imageUrl) body.image_url = imageUrl;
			if (lastPromptId) body.prompt_id = lastPromptId;
			const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify(body) });
			if (res.ok) successMsg = L.savedDraft;
			else { const d = await res.json(); error = detailToText(d, 'Error'); }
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
			if (res.ok) { successMsg = L.scheduledMsg; scheduledAt = ''; }
			else { const d = await res.json(); error = detailToText(d, 'Error'); }
		} catch (e: any) { error = e.message; }
		finally { publishing = false; }
	}

	async function publishNow() {
		if (!generatedPost) { error = L.genFirst; return; }
		if (!publishAccountId) { error = L.pickAccount; return; }
		publishing = true; error = '';
		try {
			// 1. Create as draft — status:'published' alone only writes the row,
			//    it does NOT send to the platform.
			const body: Record<string, any> = { content: generatedPost, platform, status: 'draft', account_id: publishAccountId };
			if (imageUrl) body.image_url = imageUrl;
			if (lastPromptId) body.prompt_id = lastPromptId;
			const createRes = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify(body) });
			const created = await createRes.json();
			if (!createRes.ok) { error = detailToText(created, 'Error'); return; }

			// 2. Actually publish via the real pipeline (sends to the platform).
			const pubRes = await apiFetch(`/api/posts/${created.id}/publish`, { method: 'POST' });
			const published = await pubRes.json();
			if (!pubRes.ok) { error = detailToText(published, L.publishFail); return; }
			if (published.status !== 'published') {
				error = L.publishFailStatus(published.status);
				return;
			}
			successMsg = L.publishedMsg;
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
				postDate.setHours(10, 0, 0, 0);
				// Build content from new schema
				const parts: string[] = [];
				if (item.topic) parts.push(item.topic);
				if (item.hook) parts.push('\n' + item.hook);
				if (item.outline?.length) parts.push('\n' + item.outline.map(o => `— ${o}`).join('\n'));
				if (item.cta) parts.push('\n' + item.cta);
				if (item.hashtags?.length) parts.push('\n' + item.hashtags.join(' '));
				// Legacy fallback
				const content = parts.length > 0 ? parts.join('') : (item.title ? `${item.title}\n\n${item.content}` : item.content || '');
				if (!content) continue;
				const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify({ content, platform, status: 'scheduled', scheduled_at: postDate.toISOString() }) });
				if (res.ok) saved++;
			} catch {}
		}
		savingPlan = false;
		successMsg = L.savedN(saved, contentPlan.length);
	}


	async function expandPlanItem(item: PlanItem) {
		if (!item.day) return;
		expandingItemDay = item.day;
		error = '';
		try {
			const body = {
				day: item.day,
				weekday: item.weekday,
				format: item.format,
				topic: item.topic || item.title || '',
				hook: item.hook,
				outline: item.outline,
				cta: item.cta,
				hashtags: item.hashtags,
				platform,
				language,
				model: selectedModel,
				author_style_id: (authorStyleId && authorStyleId !== '__custom__') ? authorStyleId : undefined,
				audience: audience || undefined,
				goal: 'share_insight',
			};
			const res = await apiFetch('/api/ai/expand-plan-item', { method: 'POST', body: JSON.stringify(body) });
			const data = await res.json();
			if (!res.ok) { error = detailToText(data, L.error); return; }
			expandedPosts = { ...expandedPosts, [item.day]: data.content };
		} catch (e: any) { error = e.message; }
		expandingItemDay = null;
	}

	async function expandAllWeek() {
		expandingAll = true; error = '';
		let done = 0;
		for (const item of contentPlan) {
			if (!item.day || expandedPosts[item.day]) continue;
			await expandPlanItem(item);
			done++;
			successMsg = L.expandedN(done, contentPlan.length);
		}
		expandingAll = false;
		successMsg = L.expandedCount(Object.keys(expandedPosts).length);
	}

	async function saveExpandedPosts() {
		if (Object.keys(expandedPosts).length === 0) return;
		savingPlan = true; error = '';
		const today = new Date();
		let saved = 0;
		for (const item of contentPlan) {
			const content = item.day ? expandedPosts[item.day] : null;
			if (!content) continue;
			const dayOffset = (item.day || 1) - 1;
			const postDate = new Date(today);
			postDate.setDate(today.getDate() + dayOffset);
			postDate.setHours(10, 0, 0, 0);
			try {
				const res = await apiFetch('/api/posts/', { method: 'POST', body: JSON.stringify({
					content, platform, status: 'scheduled', scheduled_at: postDate.toISOString(),
				}) });
				if (res.ok) saved++;
			} catch {}
		}
		savingPlan = false;
		successMsg = L.savedExpanded(saved);
	}

	function usePlanItemAsTopic(item: PlanItem) {
		// New schema
		if (item.topic) {
			topic = item.topic;
			if (item.hook || item.outline?.length) {
				context = [item.hook, ...(item.outline ?? [])].filter(Boolean).join('\n');
			}
		} else {
			// Legacy fallback
			topic = item.title || (item.content?.slice(0, 80) ?? '');
		}
		generatedPost = '';
		successMsg = '';
	}
</script>

<svelte:head><title>{L.title} — VYUD Publisher</title></svelte:head>

<div class="max-w-screen-xl mx-auto px-4 py-8">
	<div class="mb-6">
		<h1 class="text-2xl font-bold text-gray-100">{L.h1}</h1>
		<p class="text-sm text-gray-400 mt-1">{L.sub}</p>
	</div>

	<div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
		<!-- Left panel: form -->
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-4 h-fit">

			<!-- 1. Platform -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">{L.platform}</label>
				<div class="flex gap-2">
					{#each PLATFORMS as p}
						<button on:click={() => { platform = p; manualPromptId = ''; }}
							class="px-3 py-1.5 rounded-lg text-xs font-medium transition-colors {platform === p ? 'bg-violet-600 text-white' : 'bg-gray-800 text-gray-300 hover:bg-gray-700'}"
						>{p}</button>
					{/each}
				</div>
			</div>

			<!-- 2. Goal -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">{L.goal}</label>
				<select bind:value={goal} on:change={() => manualPromptId = ''} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					{#each platformGoals as g}<option value={g.value}>{L['goal_' + g.value]}</option>{/each}
				</select>
				<!-- Auto-selected prompt badge -->
				{#if autoPromptName && !isContentPlan}
					<p class="mt-1 text-xs text-gray-500">
						{L.template}: <span class="text-gray-400">{autoPromptName}</span>
						{#if manualPromptId}<span class="text-amber-500"> · {L.overridden}</span>{/if}
					</p>
				{/if}
			</div>

			<!-- 3. Topic -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">{L.topic}</label>
				<input type="text" bind:value={topic} placeholder={L.topicPh}
					class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
			</div>

			<!-- 4. Context -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">{L.context} <span class="text-gray-600">({L.optional})</span></label>
				<textarea bind:value={context} rows="4" placeholder={L.contextPh}
					class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
			</div>

			<!-- 5. Audience -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">{L.audience} <span class="text-gray-600">({L.optional})</span></label>
				<select bind:value={audienceSelect} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					{#each AUDIENCE_PRESETS as a}<option value={a}>{L['aud_' + AUDIENCE_PRESETS.indexOf(a)]}</option>{/each}
				</select>
				{#if audienceSelect === 'Другое'}
					<input type="text" bind:value={audienceCustom} placeholder={L.audiencePh}
						class="mt-2 w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
				{/if}
			</div>

			<!-- 6. Author style -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">{L.style} <span class="text-gray-600">({L.optional})</span></label>
				<select bind:value={authorStyleId} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					<option value="">{L.noStyle}</option>
					{#each authorStyles as s}
						<option value={s.id}>{s.is_system ? '🔒 ' : ''}{s.name}</option>
					{/each}
					<option value="__custom__">{L.customStyle}</option>
				</select>
				<!-- Style preview -->
				{#if selectedAuthorStyle}
					<p class="mt-1 text-xs text-gray-500 leading-relaxed line-clamp-2">{selectedAuthorStyle.content.slice(0, 100)}…</p>
				{/if}
			</div>

			<!-- 7. Examples (only if custom style) -->
			{#if authorStyleId === '__custom__'}
				<div>
					<label class="block text-sm text-gray-400 mb-1">{L.examples} <span class="text-gray-600">(few-shot)</span></label>
					<textarea bind:value={examples} rows="5" placeholder={L.examplesPh}
						class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
				</div>
			{/if}

			<!-- 8. Language -->
			<div>
				<label class="block text-sm text-gray-400 mb-1">{L.langLabel}</label>
				<select bind:value={language} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
					<option value="ru">{L.ruLang}</option>
					<option value="en">English</option>
				</select>
			</div>

			<!-- 9. Advanced settings (collapsed) -->
			<div class="border border-gray-700 rounded-xl overflow-hidden">
				<button on:click={() => showAdvanced = !showAdvanced}
					class="w-full flex items-center justify-between px-4 py-3 text-sm text-gray-400 hover:text-gray-200 hover:bg-gray-800 transition-colors">
					<span>{L.advanced}</span>
					<span class="text-xs">{showAdvanced ? '▲' : '▼'}</span>
				</button>
				{#if showAdvanced}
					<div class="px-4 pb-4 flex flex-col gap-3 border-t border-gray-700 pt-3">
						<div>
							<label class="block text-xs text-gray-500 mb-1">{L.modelLabel}</label>
							<input type="text" bind:value={modelQuery} placeholder={L.modelSearch} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 mb-1.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
							<select bind:value={selectedModel} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								{#if selectedModel && !filteredModels.some((m) => m.id === selectedModel)}
									<option value={selectedModel}>{selectedModel}</option>
								{/if}
								{#each filteredModels as m}
									<option value={m.id}>{m.name}{m.free ? ' · free' : ''} ({m.id})</option>
								{/each}
							</select>
						</div>
						<div>
							<label class="block text-xs text-gray-500 mb-1">{L.lengthLabel}</label>
							<select bind:value={length} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								{#each LENGTH_OPTIONS as l}<option value={l.value}>{L['len_' + l.value]}</option>{/each}
							</select>
						</div>
						{#if postTemplates.length > 0}
						<div>
							<label class="block text-xs text-gray-500 mb-1">{L.promptOverride}</label>
							<select bind:value={manualPromptId} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								<option value="">— {L.auto} ({autoPromptName || L.notSet}) —</option>
								{#each postTemplates as p}<option value={p.id}>{p.is_system ? '🔒 ' : ''}{p.name}</option>{/each}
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
					{loadingPlan ? L.genPlanBusy : L.genPlan}
				</button>
			{:else}
				<button on:click={generatePost} disabled={loadingPost}
					class="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">
					{loadingPost ? L.genBusy : L.genPost}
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
					<h2 class="font-semibold text-gray-100">{L.result}</h2>
					<textarea bind:value={generatedPost} rows="10"
						class="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-3 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y"></textarea>
					<p class="text-right text-xs text-gray-500 -mt-2">{generatedPost.length} {L.chars}</p>

					<!-- PR13: Refinement panel -->
					<div class="border border-gray-700 rounded-xl p-3 flex flex-col gap-2">
						<div class="flex items-center justify-between">
							<span class="text-xs font-medium text-gray-400">{L.refineTitle}</span>
							{#if postHistory.length > 0}
								<div class="flex gap-1">
									{#each postHistory as _, i}
										<button on:click={() => undoRefine(i)}
											class="text-xs bg-gray-800 hover:bg-gray-700 text-gray-400 px-2 py-0.5 rounded">↶ v{postHistory.length - i}</button>
									{/each}
								</div>
							{/if}
						</div>
						<div class="flex flex-wrap gap-1.5">
							{#each REFINE_PRESETS as preset}
								<button on:click={() => refinePost(preset.key)} disabled={refining}
									class="text-xs bg-gray-800 hover:bg-violet-700 disabled:opacity-50 text-gray-200 px-2.5 py-1 rounded-lg transition-colors">
									{L['refine' + preset.key[0].toUpperCase() + preset.key.slice(1)]}
								</button>
							{/each}
							<button on:click={() => showCustomRefine = !showCustomRefine}
								class="text-xs bg-gray-800 hover:bg-gray-700 text-gray-300 px-2.5 py-1 rounded-lg transition-colors">{L.customRequest}</button>
						</div>
						{#if showCustomRefine}
							<div class="flex gap-2">
								<input bind:value={customRefineInstruction}
									placeholder={L.refinePh}
									on:keydown={(e) => e.key === 'Enter' && submitCustomRefine()}
									class="flex-1 bg-gray-800 border border-gray-700 rounded-xl px-3 py-1.5 text-xs text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
								<button on:click={submitCustomRefine} disabled={refining || !customRefineInstruction.trim()}
									class="bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-white text-xs font-medium px-3 py-1.5 rounded-xl">
										{L.apply}
								</button>
							</div>
						{/if}
						{#if refining}
							<p class="text-xs text-gray-500">{L.refining}</p>
						{/if}
					</div>

					<!-- Image -->
					<div>
						<label class="block text-sm text-gray-400 mb-2">{L.image}</label>
						{#if imagePreview}
							<div class="relative mb-2">
								<img src={imagePreview} alt="preview" class="max-h-48 max-w-full object-contain rounded-xl" />
								<button on:click={removeImage} class="absolute top-2 right-2 bg-red-600 hover:bg-red-500 text-white rounded-full w-6 h-6 flex items-center justify-center text-xs">✕</button>
							</div>
						{/if}
						<div class="flex gap-2">
							<label class="flex-1 cursor-pointer">
								<input bind:this={fileInput} type="file" accept="image/*" class="hidden" on:change={handleFileSelect} />
								<span class="flex items-center justify-center gap-1 w-full bg-gray-700 hover:bg-gray-600 text-gray-300 text-xs font-medium rounded-xl py-2 transition-colors {uploadingImage ? 'opacity-60' : ''}">
									{uploadingImage ? L.loading : L.uploadBtn}
								</span>
							</label>
							<button on:click={generateImage} disabled={generatingImage}
								class="flex-1 bg-purple-700 hover:bg-purple-600 disabled:opacity-60 text-white text-xs font-medium rounded-xl py-2 transition-colors">
								{generatingImage ? L.genImgBusy : L.genImg}
							</button>
						</div>
					</div>

					{#if filteredAccounts.length > 0}
						<div>
							<label class="block text-sm text-gray-400 mb-1">{L.account}</label>
							<select bind:value={publishAccountId} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
								<option value="">{L.selectAccount}</option>
								{#each filteredAccounts as acc}<option value={acc.id}>{acc.name}</option>{/each}
							</select>
						</div>
					{/if}

					<div>
						<label class="block text-sm text-gray-400 mb-1">{L.scheduleOn}</label>
						<input type="datetime-local" bind:value={scheduledAt}
							class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"/>
					</div>

					<div class="flex gap-2 flex-wrap">
						<button on:click={savePostAsDraft} disabled={publishing}
							class="flex-1 bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-gray-100 font-semibold rounded-xl py-2.5 text-sm transition-colors">{L.draftBtn}</button>
						<button on:click={schedulePost} disabled={publishing || !scheduledAt}
							class="flex-1 bg-blue-700 hover:bg-blue-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{L.scheduleBtn}</button>
						<button on:click={publishNow} disabled={publishing || !publishAccountId}
							class="flex-1 bg-green-700 hover:bg-green-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{publishing ? '...' : L.publishBtn}</button>
					</div>
				</div>
			{/if}

			<!-- Content plan — new schema cards (PR9) -->
			{#if contentPlan.length > 0}
				<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
					<div class="flex items-center justify-between mb-4 flex-wrap gap-2">
						<h2 class="font-semibold text-gray-100">{L.planTitle(contentPlan.length)}</h2>
						<div class="flex gap-2 flex-wrap">
							<button on:click={expandAllWeek} disabled={expandingAll}
								class="text-xs bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">
								{expandingAll ? L.genBusy : L.expandWeek}
							</button>
							{#if Object.keys(expandedPosts).length > 0}
								<button on:click={saveExpandedPosts} disabled={savingPlan}
									class="text-xs bg-green-700 hover:bg-green-600 disabled:opacity-60 text-white px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">
									{savingPlan ? '...' : L.saveExpandedN(Object.keys(expandedPosts).length)}
								</button>
							{:else}
								<button on:click={savePlanAsDrafts} disabled={savingPlan}
									class="text-xs bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-gray-200 px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">
									{savingPlan ? '...' : L.outlineToDrafts}
								</button>
							{/if}
						</div>
					</div>
					<div class="flex flex-col gap-3 max-h-[600px] overflow-y-auto pr-1">
						{#each contentPlan as item, i}
							{@const hasNewSchema = !!(item.weekday || item.format || item.hook)}
							<div class="bg-gray-800 rounded-xl p-4 flex flex-col gap-2">
								<!-- Header row -->
								<div class="flex items-center justify-between gap-2">
									<div class="flex items-center gap-2 flex-wrap">
										{#if item.day || item.weekday}
											<span class="text-xs font-semibold text-violet-300">
												{item.day ? L.day(item.day) : ''}
												{item.weekday ? `· ${item.weekday}` : ''}
											</span>
										{/if}
										{#if item.format}
											<span class="text-xs bg-gray-700 text-gray-300 px-2 py-0.5 rounded-md capitalize">{item.format}</span>
										{/if}
									</div>
									<div class="flex items-center gap-2 shrink-0">
										<button on:click={() => expandPlanItem(item)} disabled={expandingItemDay === item.day || expandingAll}
											class="text-xs text-violet-400 hover:text-violet-300 disabled:opacity-50 transition-colors whitespace-nowrap">
											{expandingItemDay === item.day ? '⏳' : L.genItem}
										</button>
										<button on:click={() => usePlanItemAsTopic(item)}
											class="text-xs text-blue-400 hover:text-blue-300 transition-colors whitespace-nowrap">{L.toForm}</button>
									</div>
								</div>

								{#if hasNewSchema}
									<!-- New schema rendering -->
									{#if item.topic}
										<p class="text-sm font-semibold text-gray-100">{item.topic}</p>
									{/if}
									{#if item.hook}
										<p class="text-xs text-gray-400 italic">«{item.hook}»</p>
									{/if}
									{#if item.outline?.length}
										<ul class="text-xs text-gray-300 space-y-0.5 pl-1">
											{#each item.outline as point}
												<li class="before:content-['—'] before:mr-1 before:text-gray-500">{point}</li>
											{/each}
										</ul>
									{/if}
									<div class="flex items-center gap-3 flex-wrap mt-1">
										{#if item.cta}
											<span class="text-xs text-emerald-400">CTA: {item.cta}</span>
										{/if}
										{#if item.hashtags?.length}
											<span class="text-xs text-gray-500">{item.hashtags.join(' ')}</span>
										{/if}
									</div>
									{#if item.day && expandedPosts[item.day]}
										<div class="mt-2 bg-gray-900 border border-violet-700/40 rounded-lg p-3">
											<p class="text-xs text-violet-400 mb-1">{L.expandedPost}</p>
											<textarea bind:value={expandedPosts[item.day]} rows="6"
												class="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100 outline-none focus:ring-1 focus:ring-violet-500 resize-y"></textarea>
										</div>
									{/if}
								{:else}
									<!-- Legacy schema fallback -->
									{#if item.title}<p class="text-xs font-semibold text-gray-300">{item.title}</p>{/if}
									<p class="text-sm text-gray-200 whitespace-pre-wrap">{item.content}</p>
								{/if}
							</div>
						{/each}
					</div>
				</div>
			{/if}

			{#if !generatedPost && contentPlan.length === 0}
				<div class="bg-gray-900 border border-gray-800 rounded-2xl p-12 text-center">
					<p class="text-4xl mb-3">🤖</p>
					<p class="text-gray-400 text-sm">{L.empty}</p>
				</div>
			{/if}
		</div>
	</div>
</div>

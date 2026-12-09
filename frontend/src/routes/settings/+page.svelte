<script lang="ts">
	import { onMount } from 'svelte';
	import { browser } from '$app/environment';
	import { apiFetch } from '$lib/api';
	import { t } from '$lib/i18n';

	type Account = {
		id: string; name: string; platform: string; channel_id?: string;
		last_checked_at?: string | null; last_check_ok?: boolean | null; last_check_error?: string | null;
	};
	type Prompt = { id: string; name: string; platform: string; content: string; type?: string; is_default?: boolean; is_system?: boolean; goal?: string };

	// Accounts
	let accounts: Account[] = [];
	let loadingAccounts = true;

	// Prompts
	let prompts: Prompt[] = [];
	let loadingPrompts = true;
	let promptSubTab: 'templates' | 'styles' = 'templates';

	// Create prompt form
	let newPromptName = '';
	let newPromptPlatform = 'all';
	let newPromptType: 'post' | 'author_style' = 'post';
	let newPromptGoal = '';
	let newPromptContent = '';

	// Edit prompt
	let editPromptId: string | null = null;
	let editPrompt: Prompt = { id: '', name: '', platform: 'all', content: '', type: 'post' };
	let editPromptGoal = '';

	// Preview
	let previewResult = '';
	let previewLoading = false;

	let promptSubmitting = false;
	let forkingId: string | null = null;
	let confirmDeletePromptId: string | null = null;

	let error = '';
	let success = '';

	// Add account form
	let tgName = ''; let tgToken = ''; let tgChatId = '';
	let liName = ''; let liToken = ''; let liProfileId = '';
	let vkName = ''; let vkToken = ''; let vkGroupId = ''; let vkUserToken = '';
	let igName = ''; let igToken = ''; let igUserId = '';
	// Канал blog: OAuth нет, «учётные данные» — общий с сайтом секрет /api/revalidate.
	let blogName = ''; let blogSiteUrl = ''; let blogSecret = ''; let blogLocale = 'ru';
	// Канал dzen: учётных данных Дзена нет — Publisher сам выпускает RSS-ленту,
	// её URL вставляется в Дзен-Студии. dzenFeed — карточка с URL на экране.
	let dzenName = ''; let dzenChannelUrl = '';
	let dzenFeed: { accountId: string; name: string; url: string } | null = null;
	let dzenFeedLoadingId: string | null = null;
	let confirmRotateId: string | null = null;
	let feedCopied = false;
	// Кросспостинг Telegram → Дзен: какие Telegram-каналы копируются в Дзен.
	let mirrorEditId: string | null = null;
	let mirrorSelected: string[] = [];
	let mirrorSaving = false;
	$: telegramAccounts = accounts.filter((a) => a.platform === 'telegram');
	let xName = ''; let xToken = ''; let xUsername = '';
	let okGid = '';
	let okName = ''; let okAccessToken = ''; let okRefreshToken = ''; let okManualGid = '';
	let submitting = false;
	let deletingId: string | null = null;
	let confirmDeleteId: string | null = null;
	type EditState = { name: string; token: string; channel_id: string; upload_token: string };
	let editingId: string | null = null;
	let editState: EditState = { name: '', token: '', channel_id: '', upload_token: '' };
	let editSubmitting = false;

	let activeTab = 'accounts';

	// AI keys (BYOK)
	type ApiKey = { id: string; provider: string; key_last4: string; is_active: boolean; last_test_ok: boolean | null; last_test_error: string | null; last_tested_at: string | null };
	let apiKeys: ApiKey[] = [];
	let loadingKeys = false;
	let newKeyProvider = 'openai';
	let newKeyValue = '';
	let keySubmitting = false;
	let testingKeyId: string | null = null;

	const PROVIDERS_LIST: { value: string; label: string; placeholder: string }[] = [
		{ value: 'openai',      label: 'OpenAI',          placeholder: 'sk-...' },
		{ value: 'anthropic',   label: 'Anthropic',       placeholder: 'sk-ant-...' },
		{ value: 'google',      label: 'Google AI',       placeholder: 'AIza...' },
		{ value: 'groq',        label: 'Groq',            placeholder: 'gsk_...' },
		{ value: 'openrouter',  label: 'OpenRouter',      placeholder: 'sk-or-...' },
		{ value: 'huggingface', label: 'HuggingFace',     placeholder: 'hf_...' },
	];

	async function loadApiKeys() {
		loadingKeys = true;
		try {
			const res = await apiFetch('/api/api-keys/');
			if (res.ok) apiKeys = await res.json();
		} catch (e) {}
		loadingKeys = false;
	}

	async function saveApiKey() {
		if (!newKeyValue.trim()) { error = 'Введи ключ'; return; }
		keySubmitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/api-keys/', {
				method: 'POST',
				body: JSON.stringify({ provider: newKeyProvider, api_key: newKeyValue.trim() }),
			});
			if (res.ok) {
				success = 'Ключ сохранён (зашифрован)';
				newKeyValue = '';
				await loadApiKeys();
			} else {
				const d = await res.json();
				error = d.detail || 'Ошибка';
			}
		} catch (e: any) { error = e.message; }
		keySubmitting = false;
	}

	async function testApiKey(id: string) {
		testingKeyId = id; error = ''; success = '';
		try {
			const res = await apiFetch(`/api/api-keys/${id}/test`, { method: 'POST' });
			if (res.ok) {
				const d = await res.json();
				if (d.ok) success = '✅ Ключ работает';
				else error = `❌ ${d.error || 'Не работает'}`;
				await loadApiKeys();
			}
		} catch (e: any) { error = e.message; }
		testingKeyId = null;
	}

	async function deleteApiKey(id: string) {
		if (!confirm('Удалить этот ключ?')) return;
		try {
			const res = await apiFetch(`/api/api-keys/${id}`, { method: 'DELETE' });
			if (res.ok || res.status === 204) {
				success = 'Ключ удалён';
				await loadApiKeys();
			}
		} catch (e: any) { error = e.message; }
	}

	$: if (activeTab === 'aikeys' && apiKeys.length === 0 && !loadingKeys) loadApiKeys();

	// ── Public API keys (/v1) — ключи для внешних интеграций (N8N/Make/скрипты) ──
	type PublicKey = {
		id: string; name: string; prefix: string; scopes: string[];
		last_used_at: string | null; revoked: boolean; created_at: string;
	};
	const PUB_SCOPES: { value: string; label: string; hint: string; badge: string }[] = [
		{ value: 'posts:read',     label: 'posts:read',     hint: 'чтение постов',                         badge: 'bg-blue-900/40 text-blue-300' },
		{ value: 'posts:write',    label: 'posts:write',    hint: 'создание постов (включает posts:read)', badge: 'bg-violet-900/40 text-violet-300' },
		{ value: 'analytics:read', label: 'analytics:read', hint: 'просмотр аналитики',                    badge: 'bg-emerald-900/40 text-emerald-300' },
	];
	// Бэкенд дату отзыва не отдаёт (в таблице только булево revoked) — момент
	// отзыва запоминаем локально, чтобы показать «Отозван: …» у ключа.
	const PUB_REVOKED_AT_KEY = 'pubkey_revoked_at';

	let publicKeys: PublicKey[] = [];
	let loadingPubKeys = false;
	let pubKeysLoaded = false;

	let showPubKeyModal = false;
	let newPubKeyName = '';
	let newPubScopes: string[] = [];
	let pubKeySubmitting = false;
	let pubKeyError = '';
	// Полный ключ из ответа POST /v1/api-keys — живёт только до закрытия
	// модалки: бэкенд отдаёт его ровно один раз, дальше хранит лишь хэш.
	let createdPubKey: string | null = null;
	let pubKeyCopied = false;

	let pubConfirmRevokeId: string | null = null;
	let pubRevokingId: string | null = null;
	let pubRevokedAt: Record<string, string> = {};

	if (browser) {
		try { pubRevokedAt = JSON.parse(localStorage.getItem(PUB_REVOKED_AT_KEY) || '{}'); } catch { pubRevokedAt = {}; }
	}

	function rememberPubRevokedAt(id: string) {
		pubRevokedAt = { ...pubRevokedAt, [id]: new Date().toISOString() };
		if (browser) localStorage.setItem(PUB_REVOKED_AT_KEY, JSON.stringify(pubRevokedAt));
	}

	async function loadPublicKeys() {
		pubKeysLoaded = true;
		loadingPubKeys = true;
		try {
			const res = await apiFetch('/v1/api-keys');
			if (res.ok) publicKeys = await res.json();
		} catch (e) {}
		loadingPubKeys = false;
	}

	function openPubKeyModal() {
		newPubKeyName = '';
		newPubScopes = ['posts:read'];
		createdPubKey = null;
		pubKeyCopied = false;
		pubKeyError = '';
		showPubKeyModal = true;
	}

	function closePubKeyModal() {
		showPubKeyModal = false;
		createdPubKey = null; // ключ показан один раз — из памяти его тоже убираем
		if (pubKeysLoaded) loadPublicKeys();
	}

	function onPubModalKeydown(e: KeyboardEvent) {
		// Esc закрывает только форму. На шаге «ключ показан один раз» закрытие —
		// только явной кнопкой, чтобы случайное нажатие не потеряло ключ.
		if (e.key === 'Escape' && showPubKeyModal && !createdPubKey) closePubKeyModal();
	}

	function togglePubScope(scope: string) {
		if (scope === 'posts:write') {
			// posts:write требует posts:read — включаем его автоматически.
			newPubScopes = newPubScopes.includes(scope)
				? newPubScopes.filter((s) => s !== scope)
				: [...new Set([...newPubScopes, 'posts:read', scope])];
		} else if (scope === 'posts:read') {
			if (newPubScopes.includes(scope)) {
				if (newPubScopes.includes('posts:write')) return; // write держит read включённым
				newPubScopes = newPubScopes.filter((s) => s !== scope);
			} else {
				newPubScopes = [...newPubScopes, scope];
			}
		} else {
			newPubScopes = newPubScopes.includes(scope)
				? newPubScopes.filter((s) => s !== scope)
				: [...newPubScopes, scope];
		}
	}

	async function createPublicKey() {
		if (!newPubKeyName.trim()) { pubKeyError = 'Введи название ключа'; return; }
		pubKeySubmitting = true; pubKeyError = '';
		try {
			const res = await apiFetch('/v1/api-keys', {
				method: 'POST',
				body: JSON.stringify({ name: newPubKeyName.trim(), scopes: newPubScopes }),
			});
			const d = await res.json();
			if (!res.ok) {
				pubKeyError = (typeof d.detail === 'string' && d.detail) || 'Не удалось создать ключ';
				return;
			}
			createdPubKey = d.key;
			pubKeyCopied = false;
		} catch (e: any) { pubKeyError = e.message; }
		finally { pubKeySubmitting = false; }
	}

	async function copyCreatedPubKey() {
		if (!createdPubKey) return;
		try {
			await navigator.clipboard.writeText(createdPubKey);
			pubKeyCopied = true;
			setTimeout(() => (pubKeyCopied = false), 2000);
		} catch {
			pubKeyError = 'Не удалось скопировать — выдели ключ и скопируй вручную';
		}
	}

	async function revokePublicKey(id: string) {
		pubRevokingId = id; error = ''; success = '';
		try {
			const res = await apiFetch(`/v1/api-keys/${id}`, { method: 'DELETE' });
			if (!res.ok) {
				const d = await res.json().catch(() => ({}));
				error = (typeof d.detail === 'string' && d.detail) || 'Не удалось отозвать ключ';
				return;
			}
			rememberPubRevokedAt(id);
			success = 'Ключ отозван — интеграция с ним больше не пройдёт авторизацию';
			await loadPublicKeys();
		} catch (e: any) { error = e.message; }
		finally { pubRevokingId = null; pubConfirmRevokeId = null; }
	}

	function pubFmtDate(iso: string | null): string {
		return iso ? new Date(iso).toLocaleString('ru') : '';
	}

	$: if (activeTab === 'pubkeys' && !pubKeysLoaded) loadPublicKeys();

	const CHANNEL_LABELS: Record<string, string> = { telegram: 'Channel ID', linkedin: 'Profile / Org ID', vk: 'Group ID', instagram: 'IG User ID', x: 'Username', ok: 'Group ID (gid)', blog: 'Адрес сайта', dzen: 'Адрес канала' };
	const PLATFORM_COLORS: Record<string, string> = { telegram: 'bg-blue-500', linkedin: 'bg-blue-700', vk: 'bg-blue-400', instagram: 'bg-pink-500', x: 'bg-gray-900', ok: 'bg-orange-500', blog: 'bg-emerald-600', dzen: 'bg-neutral-700' };
	const PROMPT_PLATFORMS = ['all', 'telegram', 'linkedin', 'vk', 'instagram', 'x', 'ok', 'blog'];
	const GOAL_OPTIONS = [
		{ value: '', label: '— Не задана —' },
		{ value: 'build_audience',   label: 'Рост аудитории' },
		{ value: 'generate_leads',   label: 'Лидогенерация' },
		{ value: 'share_insight',    label: 'Поделиться экспертизой' },
		{ value: 'start_discussion', label: 'Запустить дискуссию' },
		{ value: 'entertain',        label: 'Развлечь' },
		{ value: 'content_plan',     label: 'Контент-план' },
	];
	const VARIABLE_HINTS = '{{topic}}  {{context}}  {{audience}}  {{goal}}  {{author_style}}  {{examples}}  {{platform}}  {{language}}  {{max_chars}}  {{tone}}';

	$: templatePrompts = prompts.filter(p => p.type === 'post' || !p.type);
	$: stylePrompts = prompts.filter(p => p.type === 'author_style');
	$: visiblePrompts = promptSubTab === 'templates' ? templatePrompts : stylePrompts;

	async function loadAccounts() {
		loadingAccounts = true; error = '';
		try {
			const res = await apiFetch('/api/accounts/');
			if (res.ok) accounts = await res.json();
			else { const d = await res.json(); error = d.detail || 'Error'; }
		} catch (e: any) { error = e.message; }
		finally { loadingAccounts = false; }
	}

	// ── Account health-check ──
	let checkingId: string | null = null;
	let checkingAll = false;

	function applyCheckResult(r: { id: string; ok: boolean; error?: string | null }) {
		accounts = accounts.map((a) =>
			a.id === r.id
				? { ...a, last_check_ok: r.ok, last_check_error: r.error, last_checked_at: new Date().toISOString() }
				: a
		);
	}

	async function checkAccount(id: string) {
		checkingId = id; error = '';
		try {
			const res = await apiFetch(`/api/accounts/${id}/check`, { method: 'POST' });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Ошибка проверки'; return; }
			applyCheckResult(d);
		} catch (e: any) { error = e.message; }
		finally { checkingId = null; }
	}

	async function checkAllAccounts() {
		checkingAll = true; error = '';
		try {
			const res = await apiFetch('/api/accounts/check-all', { method: 'POST' });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Ошибка проверки'; return; }
			(d.results || []).forEach(applyCheckResult);
			const bad = (d.results || []).filter((r: any) => !r.ok).length;
			success = bad ? `Проверено. Проблемных аккаунтов: ${bad}` : 'Все аккаунты в порядке ✓';
		} catch (e: any) { error = e.message; }
		finally { checkingAll = false; }
	}

	async function loadPrompts() {
		loadingPrompts = true;
		try {
			const res = await apiFetch('/api/prompts/');
			if (res.ok) prompts = await res.json();
		} catch {}
		finally { loadingPrompts = false; }
	}

	onMount(() => {
		loadAccounts();
		loadPrompts();
		// Surface the result of an OAuth round-trip (?linkedin=… / ?vk=…).
		if (browser) {
			const params = new URLSearchParams(window.location.search);
			const li = params.get('linkedin');
			if (li === 'connected') success = 'LinkedIn подключён через OAuth!';
			else if (li) error = 'Не удалось подключить LinkedIn (' + li + '). Попробуйте ещё раз.';

			const vk = params.get('vk');
			if (vk === 'connected') success = `VK подключён! Сообществ добавлено: ${params.get('groups') || ''}`.trim();
			else if (vk === 'nogroups') error = 'VK подключён, но у тебя нет сообществ с правами администратора.';
			else if (vk) error = 'Не удалось подключить VK (' + vk + '). Попробуйте ещё раз.';

			const x = params.get('x');
			if (x === 'connected') success = 'X (Twitter) подключён через OAuth!';
			else if (x) error = 'Не удалось подключить X (' + x + '). Попробуйте ещё раз.';

			const ok = params.get('ok');
			if (ok === 'connected') success = 'OK подключён!';
			else if (ok === 'badstate') error = 'Не удалось подключить OK: некорректное состояние (badstate). Попробуйте ещё раз.';
			else if (ok) error = 'Не удалось подключить OK (' + ok + '). Попробуйте ещё раз.';

			if (li || vk || x || ok) history.replaceState({}, '', '/settings');
		}
	});

	// ── Accounts ──
	function startEdit(acc: any) { editingId = acc.id; editState = { name: acc.name, token: '', channel_id: acc.channel_id || '', upload_token: '' }; confirmDeleteId = null; }
	function cancelEdit() { editingId = null; }

	async function saveEdit(id: string) {
		editSubmitting = true; error = ''; success = '';
		const payload: Record<string, string> = { name: editState.name };
		if (editState.token) payload.token = editState.token;
		if (editState.channel_id) payload.channel_id = editState.channel_id;
		if (editState.upload_token) payload.upload_token = editState.upload_token;
		try {
			const res = await apiFetch(`/api/accounts/${id}`, { method: 'PATCH', body: JSON.stringify(payload) });
			if (!res.ok) { const d = await res.json(); error = d.detail || 'Update failed'; return; }
			success = 'Аккаунт обновлён'; editingId = null; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { editSubmitting = false; }
	}

	async function deleteAccount(id: string) {
		deletingId = id; confirmDeleteId = null; error = ''; success = '';
		try {
			const res = await apiFetch(`/api/accounts/${id}`, { method: 'DELETE' });
			if (!res.ok) { const d = await res.json(); error = d.detail || 'Delete failed'; return; }
			success = 'Аккаунт удалён'; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { deletingId = null; }
	}

	async function addTelegram() {
		if (!tgName || !tgToken || !tgChatId) { error = 'Fill all Telegram fields'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/telegram', { method: 'POST', body: JSON.stringify({ name: tgName, bot_token: tgToken, channel_id: tgChatId }) });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Error'; return; }
			success = 'Telegram подключён!'; tgName = ''; tgToken = ''; tgChatId = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	async function addLinkedIn() {
		if (!liName || !liToken || !liProfileId) { error = 'Fill all LinkedIn fields'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/linkedin', { method: 'POST', body: JSON.stringify({ name: liName, access_token: liToken, profile_id: liProfileId }) });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Error'; return; }
			success = 'LinkedIn подключён!'; liName = ''; liToken = ''; liProfileId = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	async function connectLinkedInOAuth() {
		// OAuth flow: ask the backend for the consent URL (it signs our user id
		// into the state) and navigate there. LinkedIn redirects back to
		// /settings?linkedin=connected once the account is stored.
		error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/linkedin/oauth/start');
			const d = await res.json();
			if (!res.ok || !d.authorize_url) {
				error = (typeof d.detail === 'string' && d.detail) || 'LinkedIn OAuth недоступен';
				return;
			}
			window.location.href = d.authorize_url;
		} catch (e: any) { error = e.message; }
	}

	async function addVK() {
		if (!vkName || !vkToken) { error = 'Fill VK fields'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/vk', { method: 'POST', body: JSON.stringify({ name: vkName, access_token: vkToken, group_id: vkGroupId || null, user_token: vkUserToken || null }) });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Error'; return; }
			success = 'VK подключён!'; vkName = ''; vkToken = ''; vkGroupId = ''; vkUserToken = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	async function addIG() {
		if (!igName || !igToken || !igUserId) { error = 'Fill Instagram fields'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/instagram', { method: 'POST', body: JSON.stringify({ name: igName, access_token: igToken, ig_user_id: igUserId }) });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Error'; return; }
			success = 'Instagram подключён!'; igName = ''; igToken = ''; igUserId = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	async function addBlog() {
		if (!blogName || !blogSiteUrl || !blogSecret) { error = 'Заполни поля блога'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/blog', {
				method: 'POST',
				body: JSON.stringify({
					name: blogName,
					site_url: blogSiteUrl.trim(),
					revalidate_secret: blogSecret,
					default_locale: blogLocale
				})
			});
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Error'; return; }
			// Бэкенд проверяет секрет сразу при создании и пишет результат в
			// last_check_ok — если он разошёлся с сайтом, бейдж покраснеет здесь
			// же, а не на первой опубликованной статье.
			success = 'Блог подключён!'; blogName = ''; blogSiteUrl = ''; blogSecret = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	async function addDzen() {
		if (!dzenName || !dzenChannelUrl) { error = 'Заполни название и адрес канала'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/dzen', {
				method: 'POST',
				body: JSON.stringify({ name: dzenName, channel_url: dzenChannelUrl.trim() })
			});
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Error'; return; }
			// URL ленты показываем сразу: это единственное, что дальше нужно
			// сделать руками — вставить его в Дзен-Студии.
			dzenFeed = { accountId: d.id, name: d.name, url: d.feed_url };
			success = 'Дзен подключён — вставь URL ленты в Дзен-Студии';
			dzenName = ''; dzenChannelUrl = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	async function showDzenFeed(acc: Account) {
		dzenFeedLoadingId = acc.id; error = ''; success = ''; confirmRotateId = null;
		try {
			const res = await apiFetch(`/api/accounts/${acc.id}/dzen-feed`);
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Не удалось получить URL ленты'; return; }
			dzenFeed = { accountId: acc.id, name: acc.name, url: d.feed_url };
		} catch (e: any) { error = e.message; }
		finally { dzenFeedLoadingId = null; }
	}

	async function rotateDzenFeed(acc: Account) {
		dzenFeedLoadingId = acc.id; error = ''; success = ''; confirmRotateId = null;
		try {
			const res = await apiFetch(`/api/accounts/${acc.id}/dzen-feed/rotate`, { method: 'POST' });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Не удалось выпустить новый URL'; return; }
			dzenFeed = { accountId: acc.id, name: acc.name, url: d.feed_url };
			success = 'Новый URL выпущен, старый больше не работает — обнови его в Дзен-Студии';
		} catch (e: any) { error = e.message; }
		finally { dzenFeedLoadingId = null; }
	}

	async function openMirror(acc: Account) {
		if (mirrorEditId === acc.id) { mirrorEditId = null; return; }
		error = ''; success = '';
		try {
			// Текущая связь лежит в config аккаунта — его отдаёт /dzen-feed.
			const res = await apiFetch(`/api/accounts/${acc.id}/dzen-feed`);
			const d = await res.json().catch(() => ({}));
			mirrorSelected = res.ok ? [...(d.config?.mirror_from_account_ids ?? [])] : [];
			mirrorEditId = acc.id;
		} catch (e: any) { error = e.message; }
	}

	function toggleMirror(id: string) {
		mirrorSelected = mirrorSelected.includes(id)
			? mirrorSelected.filter((x) => x !== id)
			: [...mirrorSelected, id];
	}

	async function saveMirror(acc: Account) {
		mirrorSaving = true; error = ''; success = '';
		try {
			const res = await apiFetch(`/api/accounts/${acc.id}/dzen-mirror`, {
				method: 'PUT',
				body: JSON.stringify({ source_account_ids: mirrorSelected })
			});
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Не удалось сохранить'; return; }
			success = mirrorSelected.length
				? 'Готово: новые посты из выбранных Telegram-каналов будут копироваться в Дзен'
				: 'Кросспостинг в этот Дзен выключен';
			mirrorEditId = null;
		} catch (e: any) { error = e.message; }
		finally { mirrorSaving = false; }
	}

	async function copyFeedUrl() {
		if (!dzenFeed) return;
		try {
			await navigator.clipboard.writeText(dzenFeed.url);
			feedCopied = true;
			setTimeout(() => (feedCopied = false), 2000);
		} catch {
			error = 'Не удалось скопировать — выдели адрес и скопируй вручную';
		}
	}

	async function connectXOAuth() {
		// OAuth flow: ask the backend for the consent URL (PKCE verifier + our
		// user id are signed into the state) and navigate there. X redirects
		// back to /settings?x=connected once the account is stored.
		error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/x/oauth/start');
			const d = await res.json();
			if (!res.ok || !d.authorize_url) {
				error = (typeof d.detail === 'string' && d.detail) || 'X OAuth недоступен';
				return;
			}
			window.location.href = d.authorize_url;
		} catch (e: any) { error = e.message; }
	}

	async function addX() {
		if (!xName || !xToken) { error = 'Fill X fields'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/x', { method: 'POST', body: JSON.stringify({ name: xName, access_token: xToken, username: xUsername || null }) });
			const d = await res.json();
			if (!res.ok) { error = d.detail || 'Error'; return; }
			success = 'X подключён!'; xName = ''; xToken = ''; xUsername = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	async function connectOK() {
		// OAuth flow: OK has no "groups I administer" enumeration like VK, so
		// the target group id has to be known up front — we pass it as a query
		// param, the backend signs it into the state, and /ok/callback reads it
		// back out once OK redirects here to /settings?ok=connected.
		if (!okGid) { error = 'Укажи Group ID (gid)'; return; }
		error = ''; success = '';
		try {
			const res = await apiFetch(`/api/accounts/ok/oauth/start?gid=${encodeURIComponent(okGid)}`);
			const d = await res.json();
			if (!res.ok || !d.authorize_url) {
				error = (typeof d.detail === 'string' && d.detail) || 'OK OAuth недоступен';
				return;
			}
			window.location.href = d.authorize_url;
		} catch (e: any) { error = e.message; }
	}

	async function addOK() {
		if (!okName || !okAccessToken || !okManualGid) { error = 'Заполни поля OK'; return; }
		submitting = true; error = ''; success = '';
		try {
			const res = await apiFetch('/api/accounts/ok', { method: 'POST', body: JSON.stringify({ name: okName, gid: okManualGid, access_token: okAccessToken, refresh_token: okRefreshToken || null }) });
			const d = await res.json();
			if (!res.ok) { error = (typeof d.detail === 'string' && d.detail) || 'Ошибка подключения'; return; }
			success = 'OK подключён!'; okName = ''; okAccessToken = ''; okRefreshToken = ''; okManualGid = ''; await loadAccounts();
		} catch (e: any) { error = e.message; }
		finally { submitting = false; }
	}

	// ── Prompts ──
	async function createPrompt() {
		if (!newPromptName || !newPromptContent) { error = 'Заполни название и текст промпта'; return; }
		promptSubmitting = true; error = ''; success = '';
		try {
			const body: Record<string, any> = { name: newPromptName, platform: newPromptPlatform, content: newPromptContent, type: newPromptType };
			if (newPromptType === 'post' && newPromptGoal) body.goal = newPromptGoal;
			const res = await apiFetch('/api/prompts/', { method: 'POST', body: JSON.stringify(body) });
			if (!res.ok) { const d = await res.json(); error = d.detail || 'Error'; return; }
			success = 'Промпт создан';
			newPromptName = ''; newPromptContent = ''; newPromptPlatform = 'all'; newPromptGoal = '';
			newPromptType = promptSubTab === 'styles' ? 'author_style' : 'post';
			await loadPrompts();
		} catch (e: any) { error = e.message; }
		finally { promptSubmitting = false; }
	}

	function startEditPrompt(p: Prompt) {
		editPromptId = p.id;
		editPrompt = { ...p };
		editPromptGoal = p.goal || '';
		confirmDeletePromptId = null;
		previewResult = '';
	}
	function cancelEditPrompt() { editPromptId = null; previewResult = ''; }

	async function savePrompt() {
		if (!editPrompt.name || !editPrompt.content) { error = 'Название и текст обязательны'; return; }
		promptSubmitting = true; error = ''; success = '';
		try {
			const body: Record<string, any> = { name: editPrompt.name, platform: editPrompt.platform, content: editPrompt.content };
			if (editPromptGoal) body.goal = editPromptGoal;
			const res = await apiFetch(`/api/prompts/${editPrompt.id}`, { method: 'PATCH', body: JSON.stringify(body) });
			if (!res.ok) { const d = await res.json(); error = d.detail || 'Error'; return; }
			success = 'Промпт сохранён'; editPromptId = null; previewResult = ''; await loadPrompts();
		} catch (e: any) { error = e.message; }
		finally { promptSubmitting = false; }
	}

	async function previewPrompt(content: string, platform: string) {
		previewLoading = true; previewResult = '';
		try {
			const res = await apiFetch('/api/prompts/preview', {
				method: 'POST',
				body: JSON.stringify({
					template: content,
					variables: { topic: 'Тестовая тема', platform: platform || 'telegram', language: 'ru', context: 'Тестовый контекст' }
				})
			});
			const data = await res.json();
			if (!res.ok) { error = data.detail || 'Preview error'; return; }
			previewResult = data.rendered;
		} catch (e: any) { error = e.message; }
		finally { previewLoading = false; }
	}

	async function forkPrompt(p: Prompt) {
		forkingId = p.id; error = ''; success = '';
		try {
			const body: Record<string, any> = {
				name: 'Моя версия: ' + p.name,
				platform: p.platform || 'all',
				content: p.content,
				type: p.type || 'post',
			};
			if (p.goal) body.goal = p.goal;
			const res = await apiFetch('/api/prompts/', { method: 'POST', body: JSON.stringify(body) });
			if (!res.ok) { const d = await res.json(); error = d.detail || 'Error'; return; }
			success = 'Копия создана — найдёшь её в списке';
			await loadPrompts();
		} catch (e: any) { error = e.message; }
		finally { forkingId = null; }
	}

	async function deletePrompt(id: string) {
		confirmDeletePromptId = null; error = ''; success = '';
		try {
			const res = await apiFetch(`/api/prompts/${id}`, { method: 'DELETE' });
			if (!res.ok) { const d = await res.json(); error = d.detail || 'Error'; return; }
			success = 'Промпт удалён'; await loadPrompts();
		} catch (e: any) { error = e.message; }
	}
</script>

<svelte:head><title>{$t('set.title')} — VYUD Publisher</title></svelte:head>

<div class="max-w-screen-xl mx-auto px-4 py-8">
	<div class="mb-6">
		<h1 class="text-2xl font-bold text-gray-100">{$t('set.title')}</h1>
		<p class="text-sm text-gray-400 mt-1">{$t('set.subtitle')}</p>
	</div>

	<div class="flex gap-2 mb-6 border-b border-gray-800">
		{#each [['accounts', $t('set.accounts')], ['add', $t('set.addAccount')], ['prompts', 'Промпты'], ['aikeys', '🔑 AI ключи'], ['pubkeys', '🗝 API-ключи']] as [tab, label]}
			<button on:click={() => activeTab = tab}
				class="pb-3 px-4 text-sm font-medium border-b-2 transition-colors {activeTab === tab ? 'border-violet-500 text-violet-300' : 'border-transparent text-gray-400 hover:text-gray-100'}"
			>{label}</button>
		{/each}
	</div>

	{#if error}
		<div class="bg-red-900/40 border border-red-700 rounded-xl px-4 py-3 text-sm text-red-300 mb-4">{error}</div>
	{/if}
	{#if success}
		<div class="bg-green-900/40 border border-green-700 rounded-xl px-4 py-3 text-sm text-green-300 mb-4">{success}</div>
	{/if}
	{#if dzenFeed}
		<div class="bg-gray-900 border border-gray-700 rounded-2xl p-4 mb-4 flex flex-col gap-3">
			<div class="flex items-center justify-between gap-3">
				<p class="text-sm font-semibold text-gray-100">RSS-лента для Дзена — {dzenFeed.name}</p>
				<button on:click={() => (dzenFeed = null)} class="text-gray-500 hover:text-gray-200 text-sm" aria-label="Скрыть">✕</button>
			</div>
			<div class="flex gap-2">
				<input readonly value={dzenFeed.url} on:focus={(e) => e.currentTarget.select()}
					class="flex-1 min-w-0 bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-xs text-gray-100 font-mono outline-none"/>
				<button on:click={copyFeedUrl}
					class="px-4 py-2 text-sm bg-violet-600 hover:bg-violet-500 text-white rounded-xl transition-colors whitespace-nowrap">{feedCopied ? '✓ Скопировано' : 'Копировать'}</button>
			</div>
			<ol class="list-decimal ml-5 text-xs text-gray-400 space-y-1">
				<li>Открой Дзен-Студию своего канала → настройки → импорт по RSS.</li>
				<li>Вставь этот адрес. Дзен будет сам забирать из него опубликованные посты.</li>
				<li>Перед подключением опубликуй в Publisher хотя бы 3 поста в этот канал — с пустой лентой Дзен может отказать.</li>
			</ol>
			<p class="text-xs text-gray-500">Адрес секретный: кто его знает, читает ленту. Если утёк — «↻ Новый URL» у аккаунта.</p>
		</div>
	{/if}

	<!-- ── Accounts list ── -->
	{#if activeTab === 'accounts'}
		{#if loadingAccounts}
			<p class="text-gray-400">{$t('loading')}</p>
		{:else if accounts.length === 0}
			<div class="text-center py-16">
				<p class="text-4xl mb-3">📭</p>
				<p class="text-gray-400 mb-4">{$t('set.noAccounts')}</p>
				<button on:click={() => activeTab = 'add'} class="text-violet-400 hover:text-violet-300 text-sm">{$t('set.addFirst')}</button>
			</div>
		{:else}
			<div class="flex justify-end mb-4">
				<button on:click={checkAllAccounts} disabled={checkingAll}
					class="px-4 py-2 text-sm bg-gray-800 hover:bg-gray-700 disabled:opacity-60 text-gray-200 rounded-xl transition-colors flex items-center gap-2">
					{#if checkingAll}<span class="animate-spin">↻</span> Проверяю...{:else}🔍 Проверить все{/if}
				</button>
			</div>
			<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
				{#each accounts as acc (acc.id)}
					<div class="bg-gray-900 border border-gray-800 rounded-2xl p-5">
						{#if editingId === acc.id}
							<div class="flex flex-col gap-2">
								<div class="flex items-center gap-2 mb-1">
									<span class="w-6 h-6 shrink-0 rounded-full {PLATFORM_COLORS[acc.platform] || 'bg-gray-600'} flex items-center justify-center text-xs text-white font-bold">{acc.platform[0].toUpperCase()}</span>
									<span class="text-xs text-gray-400 capitalize">{acc.platform}</span>
								</div>
								<input bind:value={editState.name} placeholder="Название" class="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full"/>
								{#if acc.platform === 'dzen'}
									<!-- Токен ленты меняется только кнопкой «Новый URL», а адрес канала
									     хранится в config для сборщика статистики — API их правку не примет. -->
									<p class="text-xs text-gray-500">Для Дзена меняется только название. Новый URL ленты — кнопкой «Новый URL», другой канал — новым подключением.</p>
								{:else}
									<input bind:value={editState.token} placeholder="Новый токен (оставь пустым чтобы не менять)" class="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full font-mon ym-hide-content"/>
									<input bind:value={editState.channel_id} placeholder={CHANNEL_LABELS[acc.platform] || 'Channel ID'} class="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full"/>
								{/if}
								{#if acc.platform === 'vk'}
									<input bind:value={editState.upload_token} placeholder="Ключ пользователя для картинок (оставь пустым чтобы не менять)" class="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full font-mon ym-hide-content"/>
								{/if}
								<div class="flex gap-2 mt-1">
									<button on:click={() => saveEdit(acc.id)} disabled={editSubmitting} class="flex-1 py-2 text-xs bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white rounded-lg transition-colors font-medium">{editSubmitting ? 'Сохраняю...' : 'Сохранить'}</button>
									<button on:click={cancelEdit} class="flex-1 py-2 text-xs bg-gray-700 hover:bg-gray-600 text-gray-300 rounded-lg transition-colors">Отмена</button>
								</div>
							</div>
						{:else}
							<div class="flex items-center justify-between gap-3">
								<div class="flex items-center gap-3 min-w-0">
									<span class="w-8 h-8 shrink-0 rounded-full {PLATFORM_COLORS[acc.platform] || 'bg-gray-600'} flex items-center justify-center text-xs text-white font-bold">{acc.platform[0].toUpperCase()}</span>
									<div class="min-w-0">
										<p class="font-medium text-gray-100 text-sm truncate">{acc.name}</p>
										<div class="flex items-center gap-1.5">
											<span class="text-xs text-gray-400 capitalize">{acc.platform}</span>
											{#if acc.last_check_ok === true}
												<span class="text-xs text-green-400" title="Токен валиден">● ок</span>
											{:else if acc.last_check_ok === false}
												<span class="text-xs text-red-400 truncate" title={acc.last_check_error || 'Ошибка'}>● {acc.last_check_error || 'ошибка'}</span>
											{/if}
										</div>
									</div>
								</div>
								<div class="flex gap-1 shrink-0">
									<button on:click={() => checkAccount(acc.id)} disabled={checkingId === acc.id} class="p-1.5 text-gray-600 hover:text-blue-400 hover:bg-blue-900/30 rounded-lg transition-colors disabled:opacity-60" title="Проверить токен">
										{#if checkingId === acc.id}<span class="animate-spin text-xs">↻</span>{:else}<svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>{/if}
									</button>
									<button on:click={() => startEdit(acc)} class="p-1.5 text-gray-600 hover:text-violet-400 hover:bg-violet-900/30 rounded-lg transition-colors" title="Редактировать">
										<svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>
									</button>
									{#if confirmDeleteId === acc.id}
										<button on:click={() => deleteAccount(acc.id)} disabled={deletingId === acc.id} class="px-2 py-1 text-xs bg-red-600 hover:bg-red-500 disabled:opacity-60 text-white rounded-lg">{deletingId === acc.id ? '...' : 'Удалить?'}</button>
										<button on:click={() => confirmDeleteId = null} class="px-2 py-1 text-xs bg-gray-700 text-gray-300 rounded-lg">Нет</button>
									{:else}
										<button on:click={() => { confirmDeleteId = acc.id; editingId = null; }} class="p-1.5 text-gray-600 hover:text-red-400 hover:bg-red-900/30 rounded-lg transition-colors" title="Удалить">
											<svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
										</button>
									{/if}
								</div>
							</div>
							{#if acc.platform === 'dzen'}
								<div class="flex gap-2 mt-3 flex-wrap">
									<button on:click={() => showDzenFeed(acc)} disabled={dzenFeedLoadingId === acc.id}
										class="px-3 py-1.5 text-xs bg-gray-800 hover:bg-gray-700 disabled:opacity-60 text-gray-200 rounded-lg transition-colors">
										{dzenFeedLoadingId === acc.id ? '...' : '🔗 URL ленты'}
									</button>
									{#if confirmRotateId === acc.id}
										<button on:click={() => rotateDzenFeed(acc)} disabled={dzenFeedLoadingId === acc.id}
											class="px-3 py-1.5 text-xs bg-amber-700 hover:bg-amber-600 disabled:opacity-60 text-white rounded-lg">Старый URL перестанет работать. Выпустить?</button>
										<button on:click={() => (confirmRotateId = null)} class="px-3 py-1.5 text-xs bg-gray-700 text-gray-300 rounded-lg">Нет</button>
									{:else}
										<button on:click={() => (confirmRotateId = acc.id)}
											class="px-3 py-1.5 text-xs bg-gray-800 hover:bg-gray-700 text-gray-400 rounded-lg transition-colors"
											title="Если URL утёк: старый сразу начнёт отвечать 404">↻ Новый URL</button>
									{/if}
									<button on:click={() => openMirror(acc)}
										class="px-3 py-1.5 text-xs bg-gray-800 hover:bg-gray-700 text-gray-200 rounded-lg transition-colors"
										title="Копировать сюда посты из Telegram-каналов">↔ Telegram</button>
								</div>
								{#if mirrorEditId === acc.id}
									<div class="mt-3 border border-gray-800 rounded-xl p-3 flex flex-col gap-2">
										<p class="text-xs text-gray-300">Посты, вышедшие через Publisher в эти Telegram-каналы, сразу копируются в этот Дзен:</p>
										{#if telegramAccounts.length}
											{#each telegramAccounts as tg}
												<label class="flex items-center gap-2 text-sm text-gray-200 cursor-pointer">
													<input type="checkbox" checked={mirrorSelected.includes(tg.id)} on:change={() => toggleMirror(tg.id)} class="accent-violet-600"/>
													{tg.name}
												</label>
											{/each}
										{:else}
											<p class="text-xs text-gray-500">Подключённых Telegram-каналов нет.</p>
										{/if}
										<p class="text-xs text-gray-500">Копируется текст и картинка, коротким постом. Посты длиннее 4000 знаков не копируются — Дзену для них нужен заголовок. Уже вышедшие посты не переносятся.</p>
										<div class="flex gap-2">
											<button on:click={() => saveMirror(acc)} disabled={mirrorSaving}
												class="px-3 py-1.5 text-xs bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white rounded-lg">{mirrorSaving ? '...' : 'Сохранить'}</button>
											<button on:click={() => (mirrorEditId = null)} class="px-3 py-1.5 text-xs bg-gray-700 text-gray-300 rounded-lg">Отмена</button>
										</div>
									</div>
								{/if}
							{/if}
						{/if}
					</div>
				{/each}
			</div>
		{/if}

	<!-- ── Add account ── -->
	{:else if activeTab === 'add'}
		<div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-blue-400 mb-4">📱 Telegram</h3>
				<div class="flex flex-col gap-3">
					<input bind:value={tgName} placeholder="{$t('set.name')} (e.g. My channel)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full"/>
					<input bind:value={tgToken} placeholder="Bot Token (@BotFather)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full font-mono text-xs ym-hide-content"/>
					<input bind:value={tgChatId} placeholder="Channel ID (e.g. -100123456)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full"/>
					<button on:click={addTelegram} disabled={submitting} class="bg-blue-600 hover:bg-blue-500 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} Telegram</button>
					<details class="text-xs text-gray-500 mt-1">
						<summary class="cursor-pointer hover:text-gray-300">Как получить токен и Channel ID?</summary>
						<ol class="list-decimal ml-4 mt-2 space-y-1 text-gray-400">
							<li>Открой <span class="text-blue-400">@BotFather</span> в Telegram → <code>/newbot</code> → получи <b>Bot Token</b>.</li>
							<li>Добавь созданного бота в свой канал <b>администратором</b> с правом публикации постов.</li>
							<li>Channel ID: для публичного канала — <code>@username</code>; для приватного — числовой <code>-100…</code> (можно получить, переслав пост из канала боту <span class="text-blue-400">@userinfobot</span>).</li>
						</ol>
					</details>
				</div>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-blue-300 mb-4">💼 LinkedIn</h3>
				<div class="flex flex-col gap-3">
					<button on:click={connectLinkedInOAuth} disabled={submitting} class="bg-blue-700 hover:bg-blue-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors flex items-center justify-center gap-2">
						<span>🔗</span> Подключить через LinkedIn (OAuth)
					</button>
					<p class="text-xs text-gray-500">Рекомендуется — токен обновляется автоматически.</p>
					<details class="text-xs text-gray-500">
						<summary class="cursor-pointer hover:text-gray-300">Подключить вручную (access token)</summary>
						<div class="flex flex-col gap-3 mt-3">
							<input bind:value={liName} placeholder={$t('set.name')} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full"/>
							<input bind:value={liToken} placeholder="Access Token" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full font-mono text-xs ym-hide-content"/>
							<input bind:value={liProfileId} placeholder="Profile / Org ID" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full"/>
							<button on:click={addLinkedIn} disabled={submitting} class="bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} LinkedIn</button>
						</div>
					</details>
				</div>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-blue-200 mb-4">🔵 VK</h3>
				<div class="flex flex-col gap-3">
					<input bind:value={vkName} placeholder={$t('set.name')} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full"/>
					<input bind:value={vkToken} placeholder="Ключ доступа сообщества" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full font-mono text-xs ym-hide-content"/>
					<input bind:value={vkGroupId} placeholder="Имя или ID сообщества (e.g. my_group)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full"/>
					<input bind:value={vkUserToken} placeholder="Ключ доступа пользователя (для картинок, необязательно)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-blue-500 w-full font-mono text-xs ym-hide-content"/>
					<button on:click={addVK} disabled={submitting} class="bg-blue-500 hover:bg-blue-400 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} VK</button>
					<details class="text-xs text-gray-500 mt-1">
						<summary class="cursor-pointer hover:text-gray-300">Как получить ключ доступа сообщества?</summary>
						<ol class="list-decimal ml-4 mt-2 space-y-1 text-gray-400">
							<li>Открой своё сообщество → <b>Управление</b> → <b>Работа с API</b> → <b>Создать ключ</b>.</li>
							<li>Отметь права: <b>Управление, Стена, Фотографии</b> → создай ключ.</li>
							<li>Скопируй ключ в поле выше и впиши короткое имя сообщества (числовой ID подставится автоматически).</li>
						</ol>
					</details>
					<details class="text-xs text-gray-500 mt-1">
						<summary class="cursor-pointer hover:text-gray-300">Зачем «Ключ доступа пользователя»? (нужен для картинок)</summary>
						<div class="ml-1 mt-2 space-y-1 text-gray-400">
							<p>Текстовые посты работают с ключом сообщества. Но VK не разрешает ключу <b>сообщества</b> загружать фото на стену (ошибка 27) — для постов <b>с картинкой</b> нужен ключ <b>пользователя</b>-администратора сообщества.</p>
							<ol class="list-decimal ml-4 space-y-1">
								<li>Получи пользовательский токен с правами <b>photos, wall, groups, offline</b> (например через «VK Admin» / vkhost — приложение Standalone, implicit-flow на oauth.vk.com).</li>
								<li>Вставь его в это поле. Он хранится зашифрованным и используется только для загрузки изображений.</li>
							</ol>
							<p class="text-gray-500">Важно: токен с правом <b>offline</b> работает с сервера (не привязан к одному IP) — токены «VK Admin» / Kate Mobile обычно подходят. Можно оставить пустым — тогда сообщество публикует только текст.</p>
						</div>
					</details>
				</div>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-orange-400 mb-4">🟠 Одноклассники</h3>
				<div class="flex flex-col gap-3">
					<input bind:value={okGid} placeholder="Group ID (gid)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-orange-500 w-full"/>
					<button on:click={connectOK} disabled={submitting} class="bg-orange-500 hover:bg-orange-400 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors flex items-center justify-center gap-2">
						<span>🔗</span> Подключить через OAuth
					</button>
					<p class="text-xs text-gray-500">Рекомендуется — требует настроенного OK-приложения на сервере (см. <code>backend/OK_SETUP.md</code>). Токен обновляется автоматически.</p>
					<details class="text-xs text-gray-500">
						<summary class="cursor-pointer hover:text-gray-300">или подключить вручную (access token)</summary>
						<div class="flex flex-col gap-3 mt-3">
							<input bind:value={okName} placeholder={$t('set.name')} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-orange-500 w-full"/>
							<input bind:value={okManualGid} placeholder="Group ID (gid)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-orange-500 w-full"/>
							<input bind:value={okAccessToken} placeholder="Access Token" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-orange-500 w-full font-mono text-xs ym-hide-content"/>
							<input bind:value={okRefreshToken} placeholder="Refresh Token (необязательно)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-orange-500 w-full font-mono text-xs ym-hide-content"/>
							<p class="text-gray-500">Без refresh_token токен (~30 мин) придётся вставлять заново, пока аккаунт не переподключат через OAuth.</p>
							<button on:click={addOK} disabled={submitting} class="bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} OK</button>
						</div>
					</details>
				</div>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-pink-200 mb-4">📸 Instagram</h3>
				<div class="flex flex-col gap-3">
					<input bind:value={igName} placeholder={$t('set.name')} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-pink-500 w-full"/>
					<input bind:value={igToken} placeholder="Access Token (long-lived)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-pink-500 w-full font-mono text-xs ym-hide-content"/>
					<input bind:value={igUserId} placeholder="IG User ID (business account)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-pink-500 w-full"/>
					<p class="text-xs text-gray-500">Только business/creator аккаунты. Пост требует картинку.</p>
					<button on:click={addIG} disabled={submitting} class="bg-pink-500 hover:bg-pink-400 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} Instagram</button>
					<details class="text-xs text-gray-500 mt-1">
						<summary class="cursor-pointer hover:text-gray-300">Как получить Access Token и IG User ID?</summary>
						<ol class="list-decimal ml-4 mt-2 space-y-1 text-gray-400">
							<li>Нужен аккаунт Instagram <b>Business/Creator</b>, привязанный к Facebook-странице.</li>
							<li>Создай приложение на <span class="text-pink-300">developers.facebook.com</span> → добавь продукт <b>Instagram</b>.</li>
							<li>Получи <b>long-lived access token</b> (Graph API Explorer → обмен на долгоживущий, ~60 дней; продлевается автоматически).</li>
							<li><b>IG User ID</b>: запрос <code>GET graph.instagram.com/me?fields=user_id</code> с этим токеном.</li>
						</ol>
						<p class="mt-2 text-gray-500">Подключение в один клик появится после одобрения Meta App Review.</p>
					</details>
				</div>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-emerald-200 mb-4">📝 Блог</h3>
				<div class="flex flex-col gap-3">
					<input bind:value={blogName} placeholder={$t('set.name')} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-emerald-500 w-full"/>
					<input bind:value={blogSiteUrl} placeholder="https://vatyutov.com" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-emerald-500 w-full"/>
					<input bind:value={blogSecret} type="password" placeholder="Секрет /api/revalidate" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-emerald-500 w-full font-mono text-xs ym-hide-content"/>
					<div class="flex gap-2">
						{#each [{ value: 'ru', label: 'Русский' }, { value: 'en', label: 'English' }] as loc}
							<button type="button" on:click={() => (blogLocale = loc.value)}
								class="px-3 py-2 rounded-xl text-sm transition-colors border {blogLocale === loc.value ? 'bg-emerald-600 border-emerald-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700'}"
							>{loc.label}</button>
						{/each}
					</div>
					<p class="text-xs text-gray-500">Язык по умолчанию — подставляется, если у статьи он не указан.</p>
					<button on:click={addBlog} disabled={submitting} class="bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} блог</button>
					<details class="text-xs text-gray-500 mt-1">
						<summary class="cursor-pointer hover:text-gray-300">Где взять секрет?</summary>
						<ol class="list-decimal ml-4 mt-2 space-y-1 text-gray-400">
							<li>Это переменная <code>REVALIDATE_SECRET</code> проекта сайта на Vercel — то же самое значение.</li>
							<li>Сайт по нему пускает сброс кэша: без совпадения статья запишется в базу, но читатель её не увидит.</li>
							<li>Секрет проверяется сразу при подключении, а потом — кнопкой проверки аккаунтов.</li>
						</ol>
					</details>
				</div>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-gray-100 mb-4">🟡 Дзен</h3>
				<div class="flex flex-col gap-3">
					<input bind:value={dzenName} placeholder={$t('set.name')} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full"/>
					<input bind:value={dzenChannelUrl} placeholder="https://dzen.ru/твой_канал" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full"/>
					<p class="text-xs text-gray-500">Пароль от Дзена не нужен: Publisher выпустит RSS-ленту, а Дзен будет сам забирать из неё посты.</p>
					<button on:click={addDzen} disabled={submitting} class="bg-neutral-700 hover:bg-neutral-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} Дзен</button>
					<details class="text-xs text-gray-500 mt-1">
						<summary class="cursor-pointer hover:text-gray-300">Как это работает?</summary>
						<ol class="list-decimal ml-4 mt-2 space-y-1 text-gray-400">
							<li>Адрес канала — как в браузере: <code>https://dzen.ru/имя</code> или <code>https://dzen.ru/id/…</code>. Подойдёт и адрес из Дзен-Студии (<code>…/profile/editor/имя</code>) — он сам сведётся к публичному. По нему раз в 3 часа снимаются подписчики и просмотры.</li>
							<li>После подключения появится URL ленты — его один раз вставляешь в Дзен-Студии.</li>
							<li>Опубликованные в Publisher посты для этого канала попадают в ленту; Дзен забирает их при следующем обходе (не мгновенно).</li>
						</ol>
					</details>
				</div>
			</div>
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6">
				<h3 class="font-semibold text-gray-200 mb-4">✕ X (Twitter)</h3>
				<div class="flex flex-col gap-3">
					<button on:click={connectXOAuth} disabled={submitting} class="bg-gray-900 border border-gray-600 hover:bg-gray-800 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors flex items-center justify-center gap-2">
						<span>🔗</span> Подключить через X (OAuth)
					</button>
					<p class="text-xs text-gray-500">Рекомендуется — токен живёт ~2ч и обновляется автоматически.</p>
					<details class="text-xs text-gray-500">
						<summary class="cursor-pointer hover:text-gray-300">Подключить вручную (access token)</summary>
						<div class="flex flex-col gap-3 mt-3">
							<input bind:value={xName} placeholder={$t('set.name')} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-gray-500 w-full"/>
							<input bind:value={xToken} placeholder="Access Token" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-gray-500 w-full font-mono text-xs ym-hide-content"/>
							<input bind:value={xUsername} placeholder="Username (без @, необязательно)" class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-gray-500 w-full"/>
							<p class="text-gray-500">Без OAuth refresh_token не сохраняется — токен (~2ч) придётся вставлять заново, пока аккаунт не переподключат через OAuth.</p>
							<button on:click={addX} disabled={submitting} class="bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">{$t('set.connect')} X</button>
						</div>
					</details>
				</div>
			</div>
		</div>

	<!-- ── Prompts ── -->
	{:else if activeTab === 'prompts'}
		<!-- Sub-tabs: Шаблоны / Стили автора -->
		<div class="flex gap-1 mb-5 bg-gray-800 rounded-xl p-1 w-fit">
			<button on:click={() => { promptSubTab = 'templates'; newPromptType = 'post'; }}
				class="px-4 py-2 rounded-lg text-sm font-medium transition-colors {promptSubTab === 'templates' ? 'bg-gray-700 text-gray-100' : 'text-gray-400 hover:text-gray-200'}">
				Шаблоны ({templatePrompts.length})
			</button>
			<button on:click={() => { promptSubTab = 'styles'; newPromptType = 'author_style'; }}
				class="px-4 py-2 rounded-lg text-sm font-medium transition-colors {promptSubTab === 'styles' ? 'bg-gray-700 text-gray-100' : 'text-gray-400 hover:text-gray-200'}">
				Стили автора ({stylePrompts.length})
			</button>
		</div>

		<div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
			<!-- Create new prompt -->
			<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 h-fit">
				<h3 class="font-semibold text-violet-300 mb-4">✨ {promptSubTab === 'templates' ? 'Новый шаблон' : 'Новый стиль автора'}</h3>
				<div class="flex flex-col gap-3">
					<input bind:value={newPromptName} placeholder={promptSubTab === 'templates' ? 'Название (напр: Экспертный пост TG)' : 'Название (напр: Практик с опытом)'}
						class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full"/>
					<select bind:value={newPromptPlatform} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full">
						{#each PROMPT_PLATFORMS as p}<option value={p}>{p === 'all' ? 'Все платформы' : p}</option>{/each}
					</select>
					{#if promptSubTab === 'templates'}
					<select bind:value={newPromptGoal} class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full">
						{#each GOAL_OPTIONS as g}<option value={g.value}>{g.label}</option>{/each}
					</select>
					{/if}
					<!-- Variable hints -->
					<div class="bg-gray-800/50 border border-gray-700 rounded-lg px-3 py-2">
						<p class="text-xs text-gray-500 mb-1">Доступные переменные:</p>
						<p class="text-xs text-violet-400 font-mono leading-relaxed">{VARIABLE_HINTS}</p>
					</div>
					<textarea bind:value={newPromptContent} rows="8"
						placeholder={promptSubTab === 'templates' ? 'Напиши промпт. Используй {{topic}}, {{context}}, {{audience}}...' : 'Опиши стиль автора: манера изложения, что использовать и что избегать...'}
						class="bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full resize-y font-mono text-xs"></textarea>
					<button on:click={createPrompt} disabled={promptSubmitting}
						class="bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">
						{promptSubmitting ? 'Создаю...' : 'Создать'}
					</button>
				</div>
			</div>

			<!-- Prompt list -->
			<div class="lg:col-span-2 flex flex-col gap-3">
				{#if loadingPrompts}
					<p class="text-gray-400">{$t('loading')}</p>
				{:else if visiblePrompts.length === 0}
					<div class="text-center py-16 bg-gray-900 border border-gray-800 rounded-2xl">
						<p class="text-4xl mb-3">📝</p>
						<p class="text-gray-400 text-sm">{promptSubTab === 'templates' ? 'Шаблонов пока нет' : 'Стилей автора пока нет'}</p>
					</div>
				{:else}
					{#each visiblePrompts as p (p.id)}
						<div class="bg-gray-900 border border-gray-800 rounded-2xl p-5">
							{#if editPromptId === p.id}
								<!-- Edit mode -->
								<div class="flex flex-col gap-3">
									<input bind:value={editPrompt.name} placeholder="Название"
										class="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full"/>
									<div class="flex gap-2">
										<select bind:value={editPrompt.platform} class="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
											{#each PROMPT_PLATFORMS as pl}<option value={pl}>{pl === 'all' ? 'Все платформы' : pl}</option>{/each}
										</select>
										{#if editPrompt.type === 'post' || !editPrompt.type}
										<select bind:value={editPromptGoal} class="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
											{#each GOAL_OPTIONS as g}<option value={g.value}>{g.label}</option>{/each}
										</select>
										{/if}
									</div>
									<!-- Variable hints in edit mode -->
									<div class="bg-gray-800/50 border border-gray-700 rounded-lg px-3 py-2">
										<p class="text-xs text-gray-500 mb-1">Доступные переменные:</p>
										<p class="text-xs text-violet-400 font-mono leading-relaxed">{VARIABLE_HINTS}</p>
									</div>
									<textarea bind:value={editPrompt.content} rows="10"
										class="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 w-full resize-y font-mono"></textarea>
									<!-- Preview -->
									<button on:click={() => previewPrompt(editPrompt.content, editPrompt.platform)} disabled={previewLoading}
										class="w-full py-2 text-xs bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-gray-300 rounded-lg transition-colors">
										{previewLoading ? 'Генерирую предпросмотр...' : '👁 Предпросмотр с тестовыми данными'}
									</button>
									{#if previewResult}
										<div class="bg-gray-800 border border-violet-800/40 rounded-lg p-3">
											<p class="text-xs text-violet-400 mb-2 font-medium">Предпросмотр (тестовые данные):</p>
											<p class="text-xs text-gray-300 whitespace-pre-wrap font-mono">{previewResult}</p>
										</div>
									{/if}
									<div class="flex gap-2">
										<button on:click={savePrompt} disabled={promptSubmitting}
											class="flex-1 py-2 text-xs bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white rounded-lg font-medium">
											{promptSubmitting ? '...' : 'Сохранить'}
										</button>
										<button on:click={cancelEditPrompt} class="flex-1 py-2 text-xs bg-gray-700 hover:bg-gray-600 text-gray-300 rounded-lg">Отмена</button>
									</div>
								</div>
							{:else}
								<!-- View mode -->
								<div class="flex items-start justify-between gap-3">
									<div class="min-w-0 flex-1">
										<div class="flex items-center gap-2 mb-1 flex-wrap">
											{#if p.is_system}<span class="text-sm" title="Системный промпт — только чтение">🔒</span>{/if}
											<p class="font-medium text-gray-100 text-sm">{p.name}</p>
											{#if p.is_default}<span class="text-xs bg-violet-900/40 text-violet-300 px-2 py-0.5 rounded-full">default</span>{/if}
											<span class="text-xs text-gray-500">{p.platform === 'all' ? 'все платформы' : (p.platform || 'all')}</span>
											{#if p.goal}<span class="text-xs bg-gray-700 text-gray-400 px-2 py-0.5 rounded-full">{GOAL_OPTIONS.find(g => g.value === p.goal)?.label || p.goal}</span>{/if}
										</div>
										<p class="text-xs text-gray-400 font-mono line-clamp-2 whitespace-pre-wrap">{p.content}</p>
									</div>
									<div class="flex gap-1 shrink-0">
										{#if p.is_system}
											<!-- System prompt: fork only -->
											<button on:click={() => forkPrompt(p)} disabled={forkingId === p.id}
												class="px-2 py-1 text-xs bg-violet-700/40 hover:bg-violet-700/70 disabled:opacity-60 text-violet-300 rounded-lg transition-colors whitespace-nowrap">
												{forkingId === p.id ? '...' : '📋 Копия'}
											</button>
										{:else}
											<!-- User prompt: edit + delete -->
											<button on:click={() => startEditPrompt(p)}
												class="p-1.5 text-gray-600 hover:text-violet-400 hover:bg-violet-900/30 rounded-lg transition-colors">
												<svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>
											</button>
											{#if confirmDeletePromptId === p.id}
												<button on:click={() => deletePrompt(p.id)} class="px-2 py-1 text-xs bg-red-600 hover:bg-red-500 text-white rounded-lg">Удалить?</button>
												<button on:click={() => confirmDeletePromptId = null} class="px-2 py-1 text-xs bg-gray-700 text-gray-300 rounded-lg">Нет</button>
											{:else}
												<button on:click={() => { confirmDeletePromptId = p.id; editPromptId = null; }}
													class="p-1.5 text-gray-600 hover:text-red-400 hover:bg-red-900/30 rounded-lg transition-colors">
													<svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
												</button>
											{/if}
										{/if}
									</div>
								</div>
							{/if}
						</div>
					{/each}
				{/if}
			</div>
		</div>
	{:else if activeTab === 'aikeys'}
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-6">
			<div>
				<h2 class="font-semibold text-gray-100 mb-1">🔑 AI ключи (BYOK)</h2>
				<p class="text-xs text-gray-500">Подключи свои API-ключи. Они шифруются и используются вместо общих, что снижает расход на сервере.</p>
			</div>

			<!-- Add new key -->
			<div class="bg-gray-800 rounded-xl p-4 flex flex-col gap-3">
				<div class="text-sm font-medium text-gray-200">Добавить ключ</div>
				<div class="grid grid-cols-1 md:grid-cols-3 gap-2">
					<select bind:value={newKeyProvider} class="bg-gray-900 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">
						{#each PROVIDERS_LIST as p}<option value={p.value}>{p.label}</option>{/each}
					</select>
					<input bind:value={newKeyValue} type="password"
						placeholder={PROVIDERS_LIST.find(p => p.value === newKeyProvider)?.placeholder || 'API key'}
						class="md:col-span-2 bg-gray-900 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 ym-hide-content" />
				</div>
				<button on:click={saveApiKey} disabled={keySubmitting || !newKeyValue.trim()}
					class="self-start bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white text-sm font-semibold rounded-xl px-4 py-2 transition-colors">
					{keySubmitting ? '...' : 'Сохранить'}
				</button>
			</div>

			<!-- List of saved keys -->
			<div class="flex flex-col gap-2">
				{#if loadingKeys}
					<p class="text-sm text-gray-500">Загрузка...</p>
				{:else if apiKeys.length === 0}
					<p class="text-sm text-gray-500">Нет сохранённых ключей. Используются общие из .env.</p>
				{:else}
					{#each apiKeys as key (key.id)}
						<div class="bg-gray-800 rounded-xl p-4 flex items-center justify-between gap-3">
							<div class="flex flex-col gap-1 min-w-0">
								<div class="flex items-center gap-2">
									<span class="text-sm font-medium text-gray-200">{PROVIDERS_LIST.find(p => p.value === key.provider)?.label || key.provider}</span>
									<span class="text-xs text-gray-500 font-mono">···{key.key_last4}</span>
									{#if key.last_test_ok === true}
										<span class="text-xs text-green-400">✅</span>
									{:else if key.last_test_ok === false}
										<span class="text-xs text-red-400" title={key.last_test_error || ''}>❌</span>
									{/if}
								</div>
								{#if key.last_test_error}
									<p class="text-xs text-red-400 line-clamp-1">{key.last_test_error}</p>
								{:else if key.last_tested_at}
									<p class="text-xs text-gray-500">Проверен: {new Date(key.last_tested_at).toLocaleString('ru')}</p>
								{/if}
							</div>
							<div class="flex gap-2 shrink-0">
								<button on:click={() => testApiKey(key.id)} disabled={testingKeyId === key.id}
									class="text-xs bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-gray-200 px-3 py-1.5 rounded-lg transition-colors">
									{testingKeyId === key.id ? '...' : 'Проверить'}
								</button>
								<button on:click={() => deleteApiKey(key.id)}
									class="text-xs bg-red-900/40 hover:bg-red-900/60 text-red-300 px-3 py-1.5 rounded-lg transition-colors">Удалить</button>
							</div>
						</div>
					{/each}
				{/if}
			</div>
		</div>
	{:else if activeTab === 'pubkeys'}
		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-6">
			<div class="flex items-start justify-between gap-4">
				<div>
					<h2 class="font-semibold text-gray-100 mb-1">🗝 API-ключи (Public API)</h2>
					<p class="text-xs text-gray-500">Ключи для внешних интеграций (N8N, Make, скрипты): интеграция передаёт ключ в заголовке X-API-Key. Полный ключ показывается только один раз — при создании.</p>
				</div>
				<button on:click={openPubKeyModal}
					class="shrink-0 bg-violet-600 hover:bg-violet-500 text-white text-sm font-semibold rounded-xl px-4 py-2 transition-colors">+ Создать ключ</button>
			</div>

			<div class="flex flex-col gap-2">
				{#if loadingPubKeys}
					<p class="text-sm text-gray-500">Загрузка...</p>
				{:else if publicKeys.length === 0}
					<p class="text-sm text-gray-500">Ключей пока нет. Создай первый — и подключай интеграции через Public API.</p>
				{:else}
					{#each publicKeys as key (key.id)}
						<div class="bg-gray-800 rounded-xl p-4 flex items-center justify-between gap-3 {key.revoked ? 'opacity-60' : ''}">
							<div class="flex flex-col gap-1 min-w-0">
								<div class="flex items-center gap-2 flex-wrap">
									<span class="text-sm font-medium {key.revoked ? 'text-gray-400' : 'text-gray-200'}">{key.name}</span>
									<span class="text-xs text-gray-500 font-mono">{key.prefix}···</span>
									{#if key.revoked}
										<span class="text-xs bg-gray-700 text-gray-400 px-2 py-0.5 rounded-full">Отозван</span>
									{:else}
										<span class="text-xs bg-green-900/40 text-green-300 px-2 py-0.5 rounded-full">Активен</span>
									{/if}
									{#each key.scopes as s (s)}
										<span class="text-xs px-2 py-0.5 rounded-full {PUB_SCOPES.find((p) => p.value === s)?.badge || 'bg-gray-700 text-gray-400'}">{s}</span>
									{/each}
								</div>
								<p class="text-xs text-gray-500">
									{#if key.revoked && pubRevokedAt[key.id]}Отозван: {pubFmtDate(pubRevokedAt[key.id])} · {/if}Создан: {pubFmtDate(key.created_at)} · Использован: {key.last_used_at ? pubFmtDate(key.last_used_at) : 'никогда'}
								</p>
							</div>
							<div class="flex gap-2 shrink-0">
								{#if !key.revoked}
									{#if pubConfirmRevokeId === key.id}
										<button on:click={() => revokePublicKey(key.id)} disabled={pubRevokingId === key.id}
											class="text-xs bg-red-600 hover:bg-red-500 disabled:opacity-60 text-white px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">{pubRevokingId === key.id ? '...' : 'Ключ перестанет работать. Отозвать?'}</button>
										<button on:click={() => (pubConfirmRevokeId = null)}
											class="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300 px-3 py-1.5 rounded-lg transition-colors">Нет</button>
									{:else}
										<button on:click={() => (pubConfirmRevokeId = key.id)}
											class="text-xs bg-red-900/40 hover:bg-red-900/60 text-red-300 px-3 py-1.5 rounded-lg transition-colors">Отозвать</button>
									{/if}
								{/if}
							</div>
						</div>
					{/each}
				{/if}
			</div>
		</div>
	{/if}
</div>

<svelte:window on:keydown={onPubModalKeydown} />

{#if showPubKeyModal}
	<div
		class="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/70"
		role="presentation"
		on:click|self={() => { if (!createdPubKey) closePubKeyModal(); }}
	>
		<div
			class="bg-gray-900 border border-gray-800 rounded-2xl w-full max-w-lg p-6 shadow-2xl"
			role="dialog"
			aria-modal="true"
			aria-labelledby="pubkey-modal-title"
		>
			{#if !createdPubKey}
				<!-- Шаг 1: форма создания ключа -->
				<h2 id="pubkey-modal-title" class="font-semibold text-gray-100 mb-1">Новый API-ключ</h2>
				<p class="text-xs text-gray-500 mb-4">Ключ для Public API: внешняя интеграция передаёт его в заголовке X-API-Key.</p>
				{#if pubKeyError}
					<div class="bg-red-900/40 border border-red-700 rounded-xl px-4 py-3 text-sm text-red-300 mb-4">{pubKeyError}</div>
				{/if}
				<label for="pubkey-name" class="block text-sm text-gray-300 mb-1">Название</label>
				<input id="pubkey-name" bind:value={newPubKeyName} placeholder="Например: N8N автопостинг"
					class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500" />
				<p class="text-sm text-gray-300 mt-4 mb-2">Скоупы (права ключа)</p>
				<div class="flex flex-col gap-2">
					{#each PUB_SCOPES as s (s.value)}
						{@const readLocked = s.value === 'posts:read' && newPubScopes.includes('posts:write')}
						<label class="flex items-center gap-3 bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 cursor-pointer {readLocked ? 'opacity-60' : ''}">
							<input type="checkbox" checked={newPubScopes.includes(s.value)} disabled={readLocked}
								on:change={() => togglePubScope(s.value)} class="accent-violet-600" />
							<span class="text-xs font-mono text-gray-100">{s.label}</span>
							<span class="text-xs text-gray-500">{readLocked ? 'включён — нужен для posts:write' : s.hint}</span>
						</label>
					{/each}
				</div>
				<div class="flex gap-2 mt-5">
					<button on:click={createPublicKey} disabled={pubKeySubmitting || !newPubKeyName.trim()}
						class="flex-1 bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-2.5 text-sm transition-colors">
						{pubKeySubmitting ? 'Создаю...' : 'Создать ключ'}
					</button>
					<button on:click={closePubKeyModal}
						class="flex-1 bg-gray-700 hover:bg-gray-600 text-gray-300 rounded-xl py-2.5 text-sm transition-colors">Отмена</button>
				</div>
			{:else}
				<!-- Шаг 2: полный ключ — показывается ровно один раз -->
				<h2 id="pubkey-modal-title" class="font-semibold text-gray-100 mb-1">Ключ создан</h2>
				<div class="bg-amber-900/30 border border-amber-700/60 rounded-xl px-4 py-3 text-sm text-amber-300 mb-4">
					⚠️ Ключ больше не будет показан — скопируй его сейчас и сохрани в надёжном месте.
				</div>
				<div class="flex gap-2">
					<input readonly value={createdPubKey} on:focus={(e) => e.currentTarget.select()}
						class="flex-1 min-w-0 bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-gray-100 font-mono outline-none" />
					<button on:click={copyCreatedPubKey}
						class="px-4 py-2 text-sm bg-violet-600 hover:bg-violet-500 text-white rounded-xl transition-colors whitespace-nowrap">
						{pubKeyCopied ? '✓ Скопировано' : 'Копировать'}
					</button>
				</div>
				<p class="text-xs text-gray-500 mt-3">В запросах ключ передаётся в заголовке: <code class="text-gray-300">X-API-Key: pvk_…</code></p>
				<button on:click={closePubKeyModal}
					class="w-full mt-5 bg-gray-700 hover:bg-gray-600 text-gray-200 font-semibold rounded-xl py-2.5 text-sm transition-colors">
					Я сохранил ключ
				</button>
			{/if}
		</div>
	</div>
{/if}

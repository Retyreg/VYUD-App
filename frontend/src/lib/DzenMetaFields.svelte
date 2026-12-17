<script lang="ts">
	// Поля dzen_meta: общие для «Создать пост» и модалки редактирования.
	// Проверки — в $lib/dzen.ts (dzenProblems), здесь только ввод.
	import type { DzenFields } from '$lib/dzen';
	import { lang } from '$lib/i18n';
	import { TITLE_MAX_CHARS } from '$lib/dzen';

	export let fields: DzenFields;
	export let disabled = false;
	/** Компактный вид для модалки: мельче шрифт и отступы. */
	export let compact = false;
	export let idPrefix = 'dzen';

	let L: any;
	$: L = $lang === 'ru'
		? {
			format: 'Формат',
			fPost: 'Пост', fPostHint: 'Короткий текст до 4000 знаков, заголовок необязателен',
			fArticle: 'Статья', fArticleHint: 'От 300 знаков, нужны заголовок и обложка',
			titlePh: 'Осенний пилинг: что важно знать', title: 'Заголовок', titleOptional: ' (необязательно — иначе первая строка текста)',
			description: 'Лид (необязательно)', descriptionHint: 'Короткое описание для карточки в ленте Дзена.',
			comments: 'Кто может комментировать', cAll: 'Все', cSubs: 'Подписчики', cNone: 'Никто',
			draft: 'В черновики Дзена', draftHint: 'Дзен заберёт публикацию, но не выпустит — доопубликуешь в Дзен-Студии сам.',
			index: 'Показывать в поиске и рекомендациях',
			canonical: 'Оригинал на своём сайте (необязательно)', canonicalHint: 'Если текст уже лежит на сайте — Дзен сошлётся туда. Без UTM-меток и параметров.'
		}
		: {
			format: 'Format',
			fPost: 'Post', fPostHint: 'Short text up to 4000 characters, title optional',
			fArticle: 'Article', fArticleHint: 'From 300 characters, needs a title and a cover',
			titlePh: 'Осенний пилинг: что важно знать', title: 'Title', titleOptional: ' (optional — otherwise the first line of the text)',
			description: 'Lead (optional)', descriptionHint: 'Short description for the card in the Dzen feed.',
			comments: 'Who can comment', cAll: 'Everyone', cSubs: 'Subscribers', cNone: 'Nobody',
			draft: 'To Dzen drafts', draftHint: "Dzen will pull the publication but won't publish it — you publish it in Dzen Studio yourself.",
			index: 'Show in search and recommendations',
			canonical: 'Canonical URL on your site (optional)', canonicalHint: 'If the text already lives on your site, Dzen will link there. No UTM tags or parameters.'
		};
	const FORMATS = [
		{ value: 'post', hintKey: 'fPostHint' },
		{ value: 'article', hintKey: 'fArticleHint' }
	] as const;
	const COMMENTS = ['all', 'subscribers', 'none'] as const;

	$: label = compact ? 'block text-xs text-gray-400 mb-1' : 'block text-sm text-gray-400 mb-2';
	$: input = compact
		? 'w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 disabled:opacity-50'
		: 'w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 disabled:opacity-50';
	$: chip = compact ? 'px-3 py-1.5 rounded-lg text-xs' : 'px-4 py-2 rounded-xl text-sm font-medium';
	$: formatHint = L[FORMATS.find((f) => f.value === fields.format)?.hintKey ?? ''] ?? '';
</script>

<div class="flex flex-col {compact ? 'gap-3' : 'gap-4'}">
	<div>
		<span class={label}>{L.format}</span>
		<div class="flex gap-2">
			{#each FORMATS as f}
				<button type="button" {disabled} on:click={() => (fields.format = f.value)}
					class="{chip} transition-colors border disabled:opacity-50 {fields.format === f.value ? 'bg-violet-600 border-violet-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700'}"
				>{L[f.value === 'post' ? 'fPost' : 'fArticle']}</button>
			{/each}
		</div>
		<p class="text-xs text-gray-600 mt-1">{formatHint}</p>
	</div>

	<div>
		<label for="{idPrefix}-title" class={label}>
			{L.title}{fields.format === 'post' ? L.titleOptional : ''}
		</label>
		<input id="{idPrefix}-title" bind:value={fields.title} {disabled} maxlength={TITLE_MAX_CHARS}
			placeholder={L.titlePh} class={input}/>
	</div>

	<div>
		<label for="{idPrefix}-description" class={label}>{L.description}</label>
		<textarea id="{idPrefix}-description" bind:value={fields.description} {disabled} rows="2"
			class="{input} resize-y"></textarea>
		<p class="text-xs text-gray-600 mt-1">{L.descriptionHint}</p>
	</div>

	<div>
		<span class={label}>{L.comments}</span>
		<div class="flex gap-2 flex-wrap">
			{#each COMMENTS as c}
				<button type="button" {disabled} on:click={() => (fields.comments = c)}
					class="{chip} transition-colors border disabled:opacity-50 {fields.comments === c ? 'bg-violet-600 border-violet-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700'}"
				>{L[c === 'all' ? 'cAll' : c === 'subscribers' ? 'cSubs' : 'cNone']}</button>
			{/each}
		</div>
	</div>

	<div class="flex flex-col gap-2">
		<label class="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
			<input type="checkbox" bind:checked={fields.draft} {disabled} class="mt-0.5 accent-violet-600"/>
			<span>{L.draft}<span class="block text-xs text-gray-600">{L.draftHint}</span></span>
		</label>
		<label class="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
			<input type="checkbox" bind:checked={fields.index} {disabled} class="mt-0.5 accent-violet-600"/>
			<span>{L.index}</span>
		</label>
		<label class="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
			<input type="checkbox" bind:checked={fields.adult} {disabled} class="mt-0.5 accent-violet-600"/>
			<span>18+</span>
		</label>
	</div>

	<details class="text-xs text-gray-500">
		<summary class="cursor-pointer hover:text-gray-300">{L.canonical}</summary>
		<div class="mt-2">
			<input id="{idPrefix}-canonical" bind:value={fields.canonicalUrl} {disabled}
				placeholder="https://granestetica.ru/blog/peeling" class="{input} font-mono text-xs"/>
			<p class="text-gray-600 mt-1">{L.canonicalHint}</p>
		</div>
	</details>
</div>

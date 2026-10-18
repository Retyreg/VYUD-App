<script lang="ts">
	// Поля dzen_meta: общие для «Создать пост» и модалки редактирования.
	// Проверки — в $lib/dzen.ts (dzenProblems), здесь только ввод.
	import type { DzenFields } from '$lib/dzen';
	import { TITLE_MAX_CHARS } from '$lib/dzen';

	export let fields: DzenFields;
	export let disabled = false;
	/** Компактный вид для модалки: мельче шрифт и отступы. */
	export let compact = false;
	export let idPrefix = 'dzen';

	const FORMATS = [
		{ value: 'post', label: 'Пост', hint: 'Короткий текст до 4000 знаков, заголовок необязателен' },
		{ value: 'article', label: 'Статья', hint: 'От 300 знаков, нужны заголовок и обложка' }
	] as const;
	const COMMENTS = [
		{ value: 'all', label: 'Все' },
		{ value: 'subscribers', label: 'Подписчики' },
		{ value: 'none', label: 'Никто' }
	] as const;

	$: label = compact ? 'block text-xs text-gray-400 mb-1' : 'block text-sm text-gray-400 mb-2';
	$: input = compact
		? 'w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 disabled:opacity-50'
		: 'w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 disabled:opacity-50';
	$: chip = compact ? 'px-3 py-1.5 rounded-lg text-xs' : 'px-4 py-2 rounded-xl text-sm font-medium';
	$: formatHint = FORMATS.find((f) => f.value === fields.format)?.hint ?? '';
</script>

<div class="flex flex-col {compact ? 'gap-3' : 'gap-4'}">
	<div>
		<span class={label}>Формат</span>
		<div class="flex gap-2">
			{#each FORMATS as f}
				<button type="button" {disabled} on:click={() => (fields.format = f.value)}
					class="{chip} transition-colors border disabled:opacity-50 {fields.format === f.value ? 'bg-violet-600 border-violet-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700'}"
				>{f.label}</button>
			{/each}
		</div>
		<p class="text-xs text-gray-600 mt-1">{formatHint}</p>
	</div>

	<div>
		<label for="{idPrefix}-title" class={label}>
			Заголовок{fields.format === 'post' ? ' (необязательно — иначе первая строка текста)' : ''}
		</label>
		<input id="{idPrefix}-title" bind:value={fields.title} {disabled} maxlength={TITLE_MAX_CHARS}
			placeholder="Осенний пилинг: что важно знать" class={input}/>
	</div>

	<div>
		<label for="{idPrefix}-description" class={label}>Лид (необязательно)</label>
		<textarea id="{idPrefix}-description" bind:value={fields.description} {disabled} rows="2"
			class="{input} resize-y"></textarea>
		<p class="text-xs text-gray-600 mt-1">Короткое описание для карточки в ленте Дзена.</p>
	</div>

	<div>
		<span class={label}>Кто может комментировать</span>
		<div class="flex gap-2 flex-wrap">
			{#each COMMENTS as c}
				<button type="button" {disabled} on:click={() => (fields.comments = c.value)}
					class="{chip} transition-colors border disabled:opacity-50 {fields.comments === c.value ? 'bg-violet-600 border-violet-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700'}"
				>{c.label}</button>
			{/each}
		</div>
	</div>

	<div class="flex flex-col gap-2">
		<label class="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
			<input type="checkbox" bind:checked={fields.draft} {disabled} class="mt-0.5 accent-violet-600"/>
			<span>В черновики Дзена<span class="block text-xs text-gray-600">Дзен заберёт публикацию, но не выпустит — доопубликуешь в Дзен-Студии сам.</span></span>
		</label>
		<label class="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
			<input type="checkbox" bind:checked={fields.index} {disabled} class="mt-0.5 accent-violet-600"/>
			<span>Показывать в поиске и рекомендациях</span>
		</label>
		<label class="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
			<input type="checkbox" bind:checked={fields.adult} {disabled} class="mt-0.5 accent-violet-600"/>
			<span>18+</span>
		</label>
	</div>

	<details class="text-xs text-gray-500">
		<summary class="cursor-pointer hover:text-gray-300">Оригинал на своём сайте (необязательно)</summary>
		<div class="mt-2">
			<input id="{idPrefix}-canonical" bind:value={fields.canonicalUrl} {disabled}
				placeholder="https://granestetica.ru/blog/peeling" class="{input} font-mono text-xs"/>
			<p class="text-gray-600 mt-1">Если текст уже лежит на сайте — Дзен сошлётся туда. Без UTM-меток и параметров.</p>
		</div>
	</details>
</div>

/**
 * dzen_meta поста для канала «Дзен».
 *
 * Правила намеренно дублируют backend/services/dzen_meta.py: форма должна
 * сказать «рано» до отправки, иначе первым об этом скажет 400 от API — уже
 * после того как автор дописал текст. Расходиться они не должны; при правке
 * одного — правь другое.
 */

export const ARTICLE_MIN_CHARS = 300;
export const POST_MAX_CHARS = 4000;
export const TITLE_MAX_CHARS = 250;
export const DESCRIPTION_MAX_CHARS = 1000;

export type DzenFormat = 'article' | 'post';
export type DzenComments = 'all' | 'subscribers' | 'none';

/** Состояние полей формы. Строки — как их вводят, без нормализации. */
export type DzenFields = {
	format: DzenFormat;
	title: string;
	description: string;
	comments: DzenComments;
	index: boolean;
	adult: boolean;
	draft: boolean;
	canonicalUrl: string;
};

export function emptyDzenFields(): DzenFields {
	return {
		format: 'post',
		title: '',
		description: '',
		comments: 'all',
		index: true,
		adult: false,
		draft: false,
		canonicalUrl: ''
	};
}

/** dzen_meta из БД → поля формы. cover_url формой не правится — его несёт toDzenMeta. */
export function dzenFieldsFromMeta(meta: Record<string, any> | null | undefined): DzenFields {
	const base = emptyDzenFields();
	if (!meta) return base;
	return {
		format: meta.format === 'article' ? 'article' : 'post',
		title: meta.title ?? '',
		description: meta.description ?? '',
		comments: ['all', 'subscribers', 'none'].includes(meta.comments) ? meta.comments : 'all',
		index: meta.index ?? true,
		adult: meta.adult ?? false,
		draft: meta.draft ?? false,
		canonicalUrl: meta.canonical_url ?? ''
	};
}

/**
 * Поля формы → dzen_meta. Пустые строки и значения по умолчанию не шлём:
 * бэкенд подставит их сам, а JSON в БД остаётся читаемым.
 *
 * ``coverUrl`` — уже сохранённая в dzen_meta обложка (если была). Обложку
 * обычно задаёт картинка поста, а cover_url живёт в meta только у постов,
 * созданных через API, — терять его при правке в UI нельзя.
 */
export function toDzenMeta(f: DzenFields, coverUrl?: string | null): Record<string, any> {
	const meta: Record<string, any> = { format: f.format };
	if (f.title.trim()) meta.title = f.title.trim();
	if (f.description.trim()) meta.description = f.description.trim();
	if (f.comments !== 'all') meta.comments = f.comments;
	if (!f.index) meta.index = false;
	if (f.adult) meta.adult = true;
	if (f.draft) meta.draft = true;
	if (f.canonicalUrl.trim()) meta.canonical_url = f.canonicalUrl.trim();
	if (coverUrl) meta.cover_url = coverUrl;
	return meta;
}

/** Длина в знаках, как считает бэкенд: пробельные последовательности — один знак. */
export function dzenCharCount(text: string): number {
	return text.replace(/\s+/g, ' ').trim().length;
}

/**
 * Что мешает поставить пост в расписание. Пустой список — можно.
 * Зеркалит normalize_dzen_meta; сообщения короткие, для подсказки под формой.
 */
export function dzenProblems(
	f: DzenFields,
	content: string,
	imageUrl: string | null | undefined,
	coverUrl?: string | null
): string[] {
	const problems: string[] = [];
	const chars = dzenCharCount(content);
	const title = f.title.trim();
	if (f.format === 'article') {
		if (!title) problems.push('У статьи нужен заголовок');
		if (!imageUrl && !coverUrl) problems.push('У статьи нужна обложка — добавь изображение');
		if (chars && chars < ARTICLE_MIN_CHARS)
			problems.push(`Статья короче ${ARTICLE_MIN_CHARS} знаков (${chars}) — Дзен её не примет; сделай пост`);
	} else if (chars > POST_MAX_CHARS) {
		problems.push(`Пост длиннее ${POST_MAX_CHARS} знаков (${chars}) — Дзен превратит его в статью`);
	}
	if (!chars) problems.push('Текст публикации пустой');
	if (title.length > TITLE_MAX_CHARS) problems.push(`Заголовок длиннее ${TITLE_MAX_CHARS} знаков`);
	if (f.description.trim().length > DESCRIPTION_MAX_CHARS)
		problems.push(`Лид длиннее ${DESCRIPTION_MAX_CHARS} знаков`);
	const canonical = f.canonicalUrl.trim();
	if (canonical) {
		if (!/^https:\/\/\S+$/i.test(canonical)) problems.push('Адрес оригинала должен начинаться с https://');
		else if (/[?#]/.test(canonical)) problems.push('Адрес оригинала — без параметров и якоря (?…, #…)');
	}
	return problems;
}

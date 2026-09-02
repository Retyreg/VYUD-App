/**
 * Адрес статьи в блоге.
 *
 * Правило намеренно дублирует SLUG_RE из backend/services/providers/blog.py:
 * форма должна отказывать в плохом адресе до отправки, иначе первым, кто о нём
 * скажет, окажется 400 от API — уже после того как автор дописал статью.
 */
export const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

const RU_TO_LAT: Record<string, string> = {
	а: 'a', б: 'b', в: 'v', г: 'g', д: 'd', е: 'e', ё: 'e', ж: 'zh', з: 'z',
	и: 'i', й: 'y', к: 'k', л: 'l', м: 'm', н: 'n', о: 'o', п: 'p', р: 'r',
	с: 's', т: 't', у: 'u', ф: 'f', х: 'h', ц: 'ts', ч: 'ch', ш: 'sh',
	щ: 'sch', ъ: '', ы: 'y', ь: '', э: 'e', ю: 'yu', я: 'ya'
};

/** Заголовок → адрес: транслитерация, нижний регистр, дефисы вместо всего прочего. */
export function slugify(value: string): string {
	return value
		.toLowerCase()
		.split('')
		.map((ch) => (ch in RU_TO_LAT ? RU_TO_LAT[ch] : ch))
		.join('')
		.replace(/[^a-z0-9]+/g, '-')
		.replace(/^-+|-+$/g, '');
}

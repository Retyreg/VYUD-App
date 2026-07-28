-- LLM-аудит 2026-07-27 — чистка системных промтов
--
-- ✅ ПРИМЕНЕНО 2026-07-28 в Supabase `VyudAI` (vdduyndldbetdhwtilks) по решению
--    владельца. Оба UPDATE выполнены, проверка после применения сошлась:
--    17 системных промтов (4 author_style + 12 post + 1 content_plan),
--    ровно один is_default на content_plan.
--
--    Перед применением проверено: обе строки в ожидаемом состоянии
--    (is_system=true, не менялись с 2026-02-08); ни один пост в `posts`
--    не ссылается на них через prompt_id.
--
--    Снимок состояния «до» — prompts/_archive/2026-07-27_system_prompts_snapshot.md.
--    Откат — блок в конце файла.
--
-- Изменение неразрушающее: снимается флаг is_system, строки остаются на месте.

-- ── F5: легаси-промт от другого продукта ─────────────────────────────────────
-- «SMM-копирайтер (универсальный)» захардкожен под VYUD AI EdTech
-- (vyud.online, «PDF → тест за 30 секунд», CTA «Закажите демо»), а не под
-- Publisher. Загрузчиком недостижим: goal IS NULL, а _fetch_system_post_prompt
-- всегда фильтрует goal=eq.<цель>. При этом виден пользователям в списке
-- промтов и может быть выбран вручную.
--
-- Снимаем is_system вместо DELETE: строка остаётся для истории и для любого,
-- кто уже сослался на её id, но перестаёт предлагаться как системная.

select id, name, type, platform, goal, is_system
from prompts
where id = '86c1964f-8b3a-4487-a3b5-4d06d8864153';

update prompts
   set is_system = false,
       updated_at = now()
 where id = '86c1964f-8b3a-4487-a3b5-4d06d8864153';

-- ── F6: легаси content_plan, конфликтующий с активным ────────────────────────
-- «Контент-план (стандартный)» от 2026-02-08 обещает JSON-массив, тогда как
-- код ожидает объект {plan, week_summary}. Сейчас не выбирается только
-- потому, что активный промт новее. После правки F6 выбор идёт по
-- is_default, так что риск уже снят — но строка остаётся ловушкой.

select id, name, platform, goal, is_default, created_at
from prompts
where id = 'a1f26f62-e6e9-429a-8791-a016e5b49080';

update prompts
   set is_system = false,
       updated_at = now()
 where id = 'a1f26f62-e6e9-429a-8791-a016e5b49080';

-- ── Проверка после применения ────────────────────────────────────────────────
-- Ожидается: 17 системных промтов (4 author_style, 12 post, 1 content_plan),
-- ровно один is_default=true на content_plan.

select type, count(*) as total, count(*) filter (where is_default) as defaults
from prompts
where is_system = true
group by type
order by type;

-- ── Откат ────────────────────────────────────────────────────────────────────
-- update prompts set is_system = true
--  where id in ('86c1964f-8b3a-4487-a3b5-4d06d8864153',
--               'a1f26f62-e6e9-429a-8791-a016e5b49080');

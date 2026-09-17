-- 004_enable_rls.sql — включение RLS на схеме speech (Supabase VyudAI).
-- Применено к проду 03.09.2026, миграция `speech_enable_rls`.
--
-- Проверено перед применением, чтобы не отрезать боту доступ:
--   * владелец всех таблиц — postgres, у него rolbypassrls = true;
--   * бот коннектится через Supavisor под postgres (asyncpg-пул, backend_start
--     держится сутками) — RLS его не касается;
--   * у anon / authenticated нет ни грантов на таблицы schema speech,
--     ни USAGE на саму схему (nspacl пустой = только владелец),
--     то есть через anon-ключ они и до этого не читались.
--
-- Политик намеренно нет: таблицы серверные, ходит в них только бот под ролью,
-- обходящей RLS. Адвайзор после этого показывает по ним INFO
-- «RLS enabled, no policy» вместо CRITICAL «RLS disabled» — это и есть цель.
-- FORCE ROW LEVEL SECURITY не включаем: он ударил бы по владельцу.
--
-- Если бота когда-нибудь переведут на отдельную роль без BYPASSRLS —
-- эта миграция станет ломающей, и к ней понадобятся политики.

ALTER TABLE speech.users          ENABLE ROW LEVEL SECURITY;
ALTER TABLE speech.sessions       ENABLE ROW LEVEL SECURITY;
ALTER TABLE speech.error_log      ENABLE ROW LEVEL SECURITY;
ALTER TABLE speech.card_schedule  ENABLE ROW LEVEL SECURITY;
ALTER TABLE speech.daily_drill    ENABLE ROW LEVEL SECURITY;
ALTER TABLE speech.question_usage ENABLE ROW LEVEL SECURITY;

-- Проверка после применения:
--   select c.relname, c.relrowsecurity, c.relforcerowsecurity
--     from pg_class c join pg_namespace n on n.oid = c.relnamespace
--    where n.nspname = 'speech' and c.relkind = 'r' order by 1;
--   ожидаем relrowsecurity = true, relforcerowsecurity = false у всех шести.
--
-- Откат:
--   ALTER TABLE speech.<таблица> DISABLE ROW LEVEL SECURITY;

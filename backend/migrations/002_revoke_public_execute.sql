-- 002_revoke_public_execute.sql
-- Закрывает публичный доступ к денежным SECURITY DEFINER функциям.
-- Применено к проду 03.09.2026 (Supabase VyudAI, миграция
-- `revoke_public_execute_credit_functions`).
--
-- Что было. Функции add_credits / consume_credits(uuid,…) / apply_purchase /
-- reverse_purchase объявлены как SECURITY DEFINER: внутри они работают правами
-- владельца (postgres) и обходят RLS. Проверки вызывающего внутри нет — user_id
-- и сумма приходят аргументами. При этом EXECUTE на них имела роль PUBLIC:
-- Postgres выдаёт её на любую новую функцию по умолчанию, а 001_credits.sql
-- ничего не отзывал. Через PostgREST это давало эндпоинт
-- POST /rest/v1/rpc/add_credits, доступный по публичному anon-ключу:
--
--     {"p_user": "<любой uuid>", "p_amount": 1000000, "p_reason": "x"}
--
-- — и баланс нарисован. anon-ключ публичен не теоретически: VYUD TMA собирается
-- с VITE_SUPABASE_ANON_KEY и смотрит в этот же проект, то есть ключ лежит в
-- бандле фронтенда. apply_purchase давал вдобавок фабрикацию записи об оплате
-- Stars, reverse_purchase — обнуление чужой покупки по известному charge_id.
--
-- Следов эксплуатации на момент фикса не было: в credit_transactions только
-- списания 'image' по 5 и одно 'welcome' +10, star_purchases пуста.
--
-- Кто зовёт эти функции легально: только backend Publisher
-- (backend/payments/credits.py) и всегда с service_role-ключом. TMA работает с
-- таблицей users_credits напрямую и RPC не трогает; по остальным репозиториям
-- экосистемы вызовов нет. Поэтому отзыв прав у anon/authenticated/PUBLIC
-- ничего не ломает.
--
-- Перегрузка consume_credits(bigint, integer) была закрыта и раньше — здесь
-- она для полноты, REVOKE на ней no-op.

revoke execute on function public.add_credits(uuid, integer, text, text)
    from public, anon, authenticated;

revoke execute on function public.consume_credits(uuid, integer, text, text)
    from public, anon, authenticated;

revoke execute on function public.consume_credits(bigint, integer)
    from public, anon, authenticated;

revoke execute on function public.apply_purchase(uuid, bigint, text, integer, integer, text)
    from public, anon, authenticated;

revoke execute on function public.reverse_purchase(text)
    from public, anon, authenticated;

-- Барьер на будущее: иначе следующая функция, созданная в public, снова
-- приедет с EXECUTE для PUBLIC, и всё повторится.
alter default privileges for role postgres in schema public
    revoke execute on functions from public;

-- Проверка после применения:
--   select proname, proacl from pg_proc p
--     join pg_namespace n on n.oid = p.pronamespace
--    where n.nspname = 'public'
--      and proname in ('add_credits','consume_credits','apply_purchase','reverse_purchase');
--   ожидаем {postgres=X/postgres,service_role=X/postgres} — без anon и authenticated.
--
--   select has_function_privilege('anon','public.add_credits(uuid,integer,text,text)','execute');
--   ожидаем false.

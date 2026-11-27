-- VYUD Publisher — pre-step for 002_v3_monetization.sql
-- The legacy `public.users` table (email/telegram_chat_id) blocks creation of
-- the v3 auth-linked users table. Rename it (FKs and data are preserved).
-- Idempotent: renames only when public.users has no `id` column (legacy shape)
-- and users_legacy_v2 does not exist yet. Reversible: rename back if needed.
do $$
begin
    if exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'users')
       and not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'users' and column_name = 'id')
       and not exists (select 1 from information_schema.tables where table_schema = 'public' and table_name = 'users_legacy_v2') then
        alter table public.users rename to users_legacy_v2;
        raise notice 'renamed legacy users -> users_legacy_v2';
    else
        raise notice 'rename not needed';
    end if;
end
$$;

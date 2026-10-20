-- Migration: 2026-10-18 — канал `dzen` (RSS-лента) + статистика каналов Дзена
-- Проект Supabase: vdduyndldbetdhwtilks. НЕ ПРИМЕНЕНА — применяет Дима руками
-- в SQL Editor. Безопасна: только ADD COLUMN IF NOT EXISTS (nullable, без
-- default — таблицы не переписываются) и CREATE ... IF NOT EXISTS.
--
-- Платформа `dzen` сама по себе миграции не требует: posts.platform и
-- publisher_accounts.platform — varchar без enum и CHECK (см. 2026-09-02_blog_channel.sql).
-- Описание интеграции: docs/dzen-integration.md.

-- Поля публикации, которых нет в плоском posts.content: формат (статья/пост),
-- заголовок, обложка, флаги индексации/комментариев/18+/черновика.
-- Проверяются services/dzen_meta.py::normalize_dzen_meta.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS dzen_meta JSONB;

COMMENT ON COLUMN posts.dzen_meta IS
    'Платформа dzen: {format, title, cover_url, description, index, comments, adult, draft, canonical_url}. NULL для остальных платформ.';

-- Поиск аккаунта по токену из URL ленты /api/dzen/feed/<token>.xml.
-- Сам токен зашифрован в publisher_accounts.token (Fernet недетерминирован,
-- по шифротексту не поищешь), здесь — sha256(token) в hex.
-- Отдельная колонка, а не ключ в config: config правится PATCH-ем целиком,
-- и одна правка адреса канала тихо ломала бы ленту.
ALTER TABLE publisher_accounts ADD COLUMN IF NOT EXISTS feed_token_hash TEXT;

COMMENT ON COLUMN publisher_accounts.feed_token_hash IS
    'Платформа dzen: sha256(токен RSS-ленты) в hex. NULL для остальных платформ.';

-- Уникальность: два аккаунта с одним хэшем = одна лента на двоих.
CREATE UNIQUE INDEX IF NOT EXISTS publisher_accounts_feed_token_hash_key
    ON publisher_accounts (feed_token_hash)
    WHERE feed_token_hash IS NOT NULL;

-- Замеры канала с публичной страницы https://dzen.ru/<канал>
-- (collectors/dzen_stats, таймер vyud-dzen-stats раз в 3 часа). Append-only:
-- одна строка на замер.
--
-- Связь с аккаунтом логическая, без FK — как у tg_channel_snapshots: тип
-- publisher_accounts.id в репозитории не зафиксирован, а история замеров
-- не должна пропадать вместе с удалённым аккаунтом.
create table if not exists vyud_dzen_channel_stats (
    id bigint generated always as identity primary key,
    -- publisher_accounts.id как текст
    account_id text not null,
    -- путь канала без хоста: 'granestetica' или 'id/<24 hex>'
    channel text not null,
    captured_at timestamptz not null default now(),
    subscribers integer,
    -- сумма просмотров по карточкам, видимым на странице канала (не весь архив)
    views bigint,
    -- сколько карточек с просмотрами нашлось на странице
    publications_seen integer,
    -- откуда числа: 'json' (встроенные данные страницы) или 'text' (запасной разбор текста)
    source text
);

create index if not exists vyud_dzen_channel_stats_account_captured_idx
    on vyud_dzen_channel_stats (account_id, captured_at desc);

alter table vyud_dzen_channel_stats enable row level security;
-- Политик нет намеренно: anon/authenticated таблицу не видят, сервис-ключ
-- (сборщик и backend) RLS обходит. Скоуп по пользователю делает API.

-- Кросспостинг Telegram → Дзен (services/dzen_mirror.py): копия поста в
-- Дзен помнит, с какого поста снята. Уникальность пары (оригинал, дзен-аккаунт)
-- — это и есть защита от дублей: повторная попытка скопировать тот же пост
-- получает 409 и ничего не создаёт. Какие Telegram-аккаунты слушает дзен-аккаунт,
-- хранится в publisher_accounts.config.mirror_from_account_ids.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS mirrored_from_post_id TEXT;

COMMENT ON COLUMN posts.mirrored_from_post_id IS
    'Платформа dzen: id поста-оригинала (Telegram), с которого снята копия. NULL для остальных.';

CREATE UNIQUE INDEX IF NOT EXISTS posts_mirrored_from_account_key
    ON posts (mirrored_from_post_id, account_id)
    WHERE mirrored_from_post_id IS NOT NULL;

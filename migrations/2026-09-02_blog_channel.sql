-- Migration: 2026-09-02 — канал `blog`
-- Проект Supabase: vdduyndldbetdhwtilks (тот же, что у Publisher)
-- Применена 2026-09-02. Безопасна: две nullable-колонки без default,
-- таблицы не переписываются, существующий код их не видит.
--
-- Платформа `blog` НЕ требует миграции сама по себе: `posts.platform` и
-- `publisher_accounts.platform` — обычный varchar без enum и без CHECK
-- (проверено по pg_constraint: там только PK и FK). Набор платформ живёт в
-- services/providers/__init__.py::_REGISTRY.
--
-- Схема самого блога (blog.posts / blog.tags / blog.post_tags, RLS, гранты)
-- лежит НЕ здесь, а в репозитории сайта vatyutov.com, в migrations/0001.
-- В public у блога нет ни одной таблицы.

-- Поля статьи, которых нет в плоском posts.content: title, slug, locale,
-- excerpt, cover_url, seo, translation_group, а также выбор каналов для
-- черновиков анонсов. Отдельная колонка, а не front-matter внутри content:
-- тот же content уходит в соцсети как есть, и любой парсер разметки в нём
-- сломается на первой статье, начинающейся с «---».
ALTER TABLE posts ADD COLUMN IF NOT EXISTS blog_meta JSONB;

COMMENT ON COLUMN posts.blog_meta IS
    'Платформа blog: {title, slug, locale, excerpt, cover_url, seo, translation_group, announce_account_ids, announce_lead}. NULL для остальных платформ.';

-- Несекретная конфигурация канала. Секрет /api/revalidate лежит в
-- publisher_accounts.token и шифруется тем же services/encryption.encrypt,
-- что и токены остальных платформ (token NOT NULL, так что аккаунт без
-- секрета просто не создать).
ALTER TABLE publisher_accounts ADD COLUMN IF NOT EXISTS config JSONB;

COMMENT ON COLUMN publisher_accounts.config IS
    'Несекретные настройки канала. Для platform=blog: {site_url, default_locale}. NULL для остальных платформ.';

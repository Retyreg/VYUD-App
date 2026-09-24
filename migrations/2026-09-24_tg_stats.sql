-- Migration: 2026-09-24 — Telegram channel stats (MTProto collector)
-- Run manually in Supabase SQL Editor (project: vdduyndldbetdhwtilks)
-- Safe: only CREATE TABLE IF NOT EXISTS / CREATE INDEX IF NOT EXISTS, no data loss.
--
-- Сборщик collectors/tg_stats (systemd-таймер vyud-tg-stats на VPS) раз в 6 часов
-- снимает подписчиков и метрики последних постов по каналам Димы через MTProto
-- (Telethon, user-аккаунт). Здесь только публичные метрики каналов — персональных
-- данных нет, user_id нет, RLS включён без политик: доступ только сервис-ключом
-- (воркер и backend), как у reel_jobs, но без owner-политик.
--
-- Связь с постами Publisher — логическая, без FK:
--   posts.account_id -> publisher_accounts.channel_id ('@username')
--   posts.platform_post_id = tg_post_stats.message_id (строка/число)
-- FK невозможен: собираем и посты, опубликованные мимо Publisher.

-- Подписчики канала на момент замера. Одна строка на замер (раз в 6 часов).
create table if not exists tg_channel_snapshots (
    id bigint generated always as identity primary key,
    -- username канала без '@', в нижнем регистре: 'vyud_ai'
    channel text not null,
    captured_at timestamptz not null default now(),
    subscribers integer not null
);

create index if not exists tg_channel_snapshots_channel_captured_idx
    on tg_channel_snapshots (channel, captured_at desc);

-- Метрики поста. Уникальность (channel, message_id, captured_on): храним
-- последний замер за календарные сутки (UTC), сборщик делает upsert —
-- повторный прогон в тот же день перезаписывает строку, а не плодит новые.
-- captured_on — отдельная колонка, потому что уникальный индекс по
-- (captured_at::date) Postgres не примет: приведение timestamptz->date
-- не immutable (зависит от timezone).
create table if not exists tg_post_stats (
    id bigint generated always as identity primary key,
    channel text not null,
    message_id bigint not null,
    posted_at timestamptz not null,
    captured_at timestamptz not null default now(),
    captured_on date not null default (now() at time zone 'utc')::date,
    views integer,
    forwards integer,
    replies integer,
    -- сумма всех реакций поста
    reactions integer,
    unique (channel, message_id, captured_on)
);

create index if not exists tg_post_stats_channel_posted_idx
    on tg_post_stats (channel, posted_at desc);
create index if not exists tg_post_stats_channel_message_captured_idx
    on tg_post_stats (channel, message_id, captured_at desc);

alter table tg_channel_snapshots enable row level security;
alter table tg_post_stats enable row level security;
-- Политик нет намеренно: anon/authenticated не видят таблицы, сервис-ключ RLS обходит.

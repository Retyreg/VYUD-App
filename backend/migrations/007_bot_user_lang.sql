-- VYUD — Bot UI language preference (007_bot_user_lang.sql)
-- Run once in the Supabase SQL Editor. Idempotent: safe to re-run.
-- Stores the /lang choice of @VyudPublisherBot users so every bot message
-- (welcome, n8n lead magnet, webinar registration + reminders, billing)
-- is served in the chosen language. bot_lead detects the language from
-- Telegram's language_code on first contact (en* -> en, else ru) and writes
-- it here; the stored row always wins over detection afterwards.

create table if not exists public.bot_user_lang (
    telegram_id bigint primary key,
    lang        text not null default 'ru' check (lang in ('ru', 'en')),
    updated_at  timestamptz not null default now()
);

-- =========================================================
-- Security
-- =========================================================

-- Written exclusively by the publisher-api service role (RLS bypasses
-- service_role). No anon/authenticated policies on purpose: language
-- preferences are internal bot state.
alter table public.bot_user_lang enable row level security;

revoke all on public.bot_user_lang from anon, authenticated;

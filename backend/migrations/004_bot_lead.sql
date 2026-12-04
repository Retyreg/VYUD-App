-- VYUD Publisher — Bot lead-magnet state (004_bot_lead.sql)
-- Run once in the Supabase SQL Editor. Idempotent: safe to re-run.
-- Persists @VyudPublisherBot idea→post sessions and the free-draft gate
-- so a publisher-api restart no longer drops bot state.

-- =========================================================
-- Tables
-- =========================================================

-- One row per active bot flow (idea→post). state is a JSONB blob:
-- {"step": "awaiting_voice|confirm|platform|draft_ready", "idea": "...", "platform": "..."}
create table if not exists public.bot_sessions (
    chat_id    bigint primary key,
    state      jsonb not null default '{}'::jsonb,
    updated_at timestamptz not null default now()
);

-- One row per telegram user that used a free (unlinked) draft.
-- The bot denies a new free draft while now() - last_used_at < 24h.
create table if not exists public.bot_free_drafts (
    telegram_id  bigint primary key,
    last_used_at timestamptz not null default now()
);

create index if not exists bot_sessions_updated_idx
    on public.bot_sessions (updated_at desc);

-- =========================================================
-- Security
-- =========================================================

-- These tables are written exclusively by the publisher-api service role
-- (RLS bypasses service_role). No anon/authenticated policies on purpose:
-- bot sessions contain user idea drafts and must not be public.
alter table public.bot_sessions enable row level security;
alter table public.bot_free_drafts enable row level security;

revoke all on public.bot_sessions from anon, authenticated;
revoke all on public.bot_free_drafts from anon, authenticated;

-- VYUD Publisher — Webinar registrations (006_webinar_registrations.sql)
-- Run once in the Supabase SQL Editor. Idempotent: safe to re-run.
-- Stores @VyudPublisherBot webinar sign-ups (command /webinar or the
-- ?start=webinar_22dec_ahub deep link). One row per telegram user —
-- the primary key is what makes bot_lead.webinar_register idempotent.

create table if not exists public.webinar_registrations (
    telegram_id bigint primary key,
    source      text not null default 'direct',
    created_at  timestamptz not null default now()
);

-- =========================================================
-- Security
-- =========================================================

-- Written exclusively by the publisher-api service role (RLS bypasses
-- service_role). No anon/authenticated policies on purpose: registration
-- data must not be public.
alter table public.webinar_registrations enable row level security;

revoke all on public.webinar_registrations from anon, authenticated;

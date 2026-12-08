-- VYUD Publisher — Public REST API keys (005_public_api_keys.sql)
-- Run once in the Supabase SQL Editor. Idempotent: safe to re-run.
-- Backs the /v1 public API (docs/SPRINT_PRD.md, P1): integrations (N8N/Make)
-- authenticate with an X-API-Key header; only the sha256 hash is stored.

-- =========================================================
-- Tables
-- =========================================================

-- One row per public API key. The plaintext key is shown ONCE at creation
-- (prefix = its first 8 characters for the UI); afterwards only key_hash is
-- ever consulted, so a database leak can never reveal a working key.
create table if not exists public.public_api_keys (
    id           uuid primary key default gen_random_uuid(),
    user_id      uuid not null references auth.users (id) on delete cascade,
    name         text not null default 'API key',
    key_hash     text not null unique,          -- sha256 hex of "pvk_<token_urlsafe>"
    prefix       text not null,                 -- first 8 chars, display only
    scopes       jsonb not null default '[]'::jsonb,
                 -- subset of ("posts:read", "posts:write", "analytics:read")
    last_used_at timestamptz,
    revoked      boolean not null default false,
    created_at   timestamptz not null default now()
);

-- The auth path hashes the presented X-API-Key and looks it up directly.
create index if not exists public_api_keys_key_hash_idx
    on public.public_api_keys (key_hash);

-- Key-management UI lists the caller's keys.
create index if not exists public_api_keys_user_idx
    on public.public_api_keys (user_id, created_at desc);

-- =========================================================
-- Security
-- =========================================================

-- This table is read/written exclusively by the publisher-api service role
-- (RLS bypasses service_role), same trust model as bot_sessions. No
-- anon/authenticated policies on purpose: key hashes must never be readable
-- by the client that owns the key.
alter table public.public_api_keys enable row level security;

revoke all on public.public_api_keys from anon, authenticated;

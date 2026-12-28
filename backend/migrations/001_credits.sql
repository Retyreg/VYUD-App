-- VYUD Publisher — Telegram Stars credits monetization
-- Run once in the Supabase SQL Editor.
-- Idempotent: safe to re-run.

-- =========================================================
-- Tables
-- =========================================================

-- Current credit balance per user (one row per user).
create table if not exists public.credit_balances (
    user_id    uuid primary key references auth.users (id) on delete cascade,
    balance    integer not null default 0 check (balance >= 0),
    updated_at timestamptz not null default now()
);

-- Append-only ledger of every credit change (audit trail).
create table if not exists public.credit_transactions (
    id            bigint generated always as identity primary key,
    user_id       uuid not null references auth.users (id) on delete cascade,
    delta         integer not null,            -- +bought, -consumed
    balance_after integer not null,
    reason        text not null,               -- e.g. 'purchase:pro', 'ai_generate'
    ref           text,                        -- optional reference (charge id, post id)
    created_at    timestamptz not null default now()
);
create index if not exists credit_transactions_user_idx
    on public.credit_transactions (user_id, created_at desc);

-- One row per successful Stars purchase. charge id is unique => idempotent crediting.
create table if not exists public.star_purchases (
    id                         bigint generated always as identity primary key,
    user_id                    uuid references auth.users (id) on delete set null,
    telegram_id                bigint not null,
    package_id                 text not null,
    credits                    integer not null,
    stars                      integer not null,
    telegram_payment_charge_id text not null unique,
    refunded                   boolean not null default false,
    created_at                 timestamptz not null default now()
);

-- Maps a Telegram user to a VYUD (Supabase auth) user.
create table if not exists public.telegram_links (
    telegram_id bigint primary key,
    user_id     uuid not null references auth.users (id) on delete cascade,
    username    text,
    linked_at   timestamptz not null default now()
);
create index if not exists telegram_links_user_idx on public.telegram_links (user_id);

-- One-time deep-link tokens issued by the web app to bind a Telegram account.
create table if not exists public.telegram_link_tokens (
    token      text primary key,
    user_id    uuid not null references auth.users (id) on delete cascade,
    created_at timestamptz not null default now(),
    expires_at timestamptz not null,
    used       boolean not null default false
);

-- =========================================================
-- Atomic credit functions (security definer = run as owner,
-- callable from the backend via service role RPC).
-- =========================================================

-- Consume credits atomically. Returns the new balance, or -1 if insufficient.
create or replace function public.consume_credits(
    p_user   uuid,
    p_cost   integer,
    p_reason text,
    p_ref    text default null
) returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    new_balance integer;
begin
    if p_cost <= 0 then
        raise exception 'cost must be positive';
    end if;

    update public.credit_balances
       set balance = balance - p_cost,
           updated_at = now()
     where user_id = p_user
       and balance >= p_cost
    returning balance into new_balance;

    if new_balance is null then
        return -1;  -- insufficient funds (or no balance row)
    end if;

    insert into public.credit_transactions (user_id, delta, balance_after, reason, ref)
    values (p_user, -p_cost, new_balance, p_reason, p_ref);

    return new_balance;
end;
$$;

-- Add credits atomically (purchase / refund-reversal / manual grant).
create or replace function public.add_credits(
    p_user   uuid,
    p_amount integer,
    p_reason text,
    p_ref    text default null
) returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    new_balance integer;
begin
    insert into public.credit_balances (user_id, balance)
    values (p_user, p_amount)
    on conflict (user_id)
        do update set balance = public.credit_balances.balance + excluded.balance,
                      updated_at = now()
    returning balance into new_balance;

    insert into public.credit_transactions (user_id, delta, balance_after, reason, ref)
    values (p_user, p_amount, new_balance, p_reason, p_ref);

    return new_balance;
end;
$$;

-- Apply a Stars purchase atomically and idempotently.
-- Inserts the purchase row (unique charge id) and credits the balance in one
-- transaction. Returns the new balance, or NULL if this charge was already
-- processed (Telegram webhook retry) so the caller never double-credits.
create or replace function public.apply_purchase(
    p_user        uuid,
    p_telegram_id bigint,
    p_package     text,
    p_credits     integer,
    p_stars       integer,
    p_charge_id   text
) returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    affected integer := 0;
    new_balance integer;
begin
    insert into public.star_purchases
        (user_id, telegram_id, package_id, credits, stars, telegram_payment_charge_id)
    values (p_user, p_telegram_id, p_package, p_credits, p_stars, p_charge_id)
    on conflict (telegram_payment_charge_id) do nothing;

    get diagnostics affected = row_count;
    if affected = 0 then
        return null;  -- already processed
    end if;

    select public.add_credits(p_user, p_credits, 'purchase:' || p_package, p_charge_id)
      into new_balance;
    return new_balance;
end;
$$;

-- Reverse a refunded purchase: mark refunded and subtract the credits
-- (never below zero). Returns the new balance, or NULL if not found / already refunded.
create or replace function public.reverse_purchase(p_charge_id text)
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    rec public.star_purchases%rowtype;
    old_balance integer;
    new_balance integer;
begin
    select * into rec from public.star_purchases
     where telegram_payment_charge_id = p_charge_id and refunded = false
     for update;
    if not found then
        return null;
    end if;

    update public.star_purchases set refunded = true
     where telegram_payment_charge_id = p_charge_id;

    select balance into old_balance from public.credit_balances
     where user_id = rec.user_id;

    update public.credit_balances
       set balance = greatest(coalesce(old_balance, 0) - rec.credits, 0),
           updated_at = now()
     where user_id = rec.user_id
    returning balance into new_balance;

    -- Record the ACTUAL change (clamped at zero), not a flat -credits, so the
    -- ledger stays consistent when some purchased credits were already spent.
    insert into public.credit_transactions (user_id, delta, balance_after, reason, ref)
    values (
        rec.user_id,
        coalesce(new_balance, 0) - coalesce(old_balance, 0),
        coalesce(new_balance, 0),
        'refund:' || rec.package_id,
        p_charge_id
    );

    return new_balance;
end;
$$;

-- =========================================================
-- Row Level Security
-- Users may read their own balance/ledger; all writes happen
-- through the security-definer functions or the service role.
-- =========================================================

alter table public.credit_balances     enable row level security;
alter table public.credit_transactions enable row level security;
alter table public.star_purchases      enable row level security;
alter table public.telegram_links      enable row level security;
-- no policy by design — one-time link tokens are service-role only, never exposed via the Data API
alter table public.telegram_link_tokens enable row level security;

drop policy if exists "own balance" on public.credit_balances;
create policy "own balance" on public.credit_balances
    for select using (auth.uid() = user_id);

drop policy if exists "own transactions" on public.credit_transactions;
create policy "own transactions" on public.credit_transactions
    for select using (auth.uid() = user_id);

drop policy if exists "own purchases" on public.star_purchases;
create policy "own purchases" on public.star_purchases
    for select using (auth.uid() = user_id);

drop policy if exists "own link" on public.telegram_links;
create policy "own link" on public.telegram_links
    for select using (auth.uid() = user_id);

-- Note: the service role key bypasses RLS, so the backend can read/write freely.

-- =========================================================
-- Grants: ensure the backend service_role can use this schema.
-- service_role bypasses RLS; these grants cover table/sequence/function
-- privileges so a fresh project has them without manual SQL.
-- =========================================================

grant usage on schema public to service_role;
grant all privileges on all tables in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;
grant execute on all functions in schema public to service_role;

-- =========================================================
-- И сразу отбираем EXECUTE у всех остальных.
-- Функции выше — SECURITY DEFINER и обходят RLS, а Postgres по умолчанию даёт
-- EXECUTE роли PUBLIC. Без этих строк свежий проект поднимается с открытым
-- POST /rest/v1/rpc/add_credits под публичным anon-ключом. Подробности и
-- разбор — в 002_revoke_public_execute.sql.
-- =========================================================

revoke execute on function public.add_credits(uuid, integer, text, text)
    from public, anon, authenticated;

revoke execute on function public.consume_credits(uuid, integer, text, text)
    from public, anon, authenticated;

revoke execute on function public.apply_purchase(uuid, bigint, text, integer, integer, text)
    from public, anon, authenticated;

revoke execute on function public.reverse_purchase(text)
    from public, anon, authenticated;

alter default privileges for role postgres in schema public
    revoke execute on functions from public;

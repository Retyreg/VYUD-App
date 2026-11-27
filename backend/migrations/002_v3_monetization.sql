-- VYUD Publisher v3.0 Monetization schema
-- Idempotent: safe to re-run

-- 1. User profile extensions (public.users, NOT auth.users)
create table if not exists public.users (
    id uuid primary key references auth.users(id) on delete cascade,
    email text,
    telegram_id bigint unique,
    tier text not null default 'free' check (tier in ('free','pro','business')),
    extra_text_credits integer not null default 0,
    extra_image_credits integer not null default 0,
    lead_magnet_claimed boolean not null default false,
    link_code text unique,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

alter table public.users enable row level security;
drop policy if exists "own profile" on public.users;
create policy "own profile" on public.users for select using (auth.uid() = id);
drop policy if exists "update own profile" on public.users;
create policy "update own profile" on public.users for update using (auth.uid() = id);
drop policy if exists "insert own profile" on public.users;
create policy "insert own profile" on public.users for insert with check (auth.uid() = id);

create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
    insert into public.users (id, email) values (new.id, new.email) on conflict (id) do nothing;
    return new;
end;
$$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute procedure public.handle_new_user();

-- 2. Subscriptions (recurring Pro/Business via Telegram Stars)
create table if not exists public.subscriptions (
    id bigint generated always as identity primary key,
    user_id uuid not null references public.users(id) on delete cascade,
    tier text not null check (tier in ('pro','business')),
    status text not null default 'active' check (status in ('active','canceled','past_due','expired')),
    stars_price integer not null,
    telegram_charge_id text unique,
    current_period_start timestamptz not null default now(),
    current_period_end timestamptz not null,
    auto_renew boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists subscriptions_user_idx on public.subscriptions(user_id);
create index if not exists subscriptions_charge_idx on public.subscriptions(telegram_charge_id);

alter table public.subscriptions enable row level security;
drop policy if exists "own subscriptions" on public.subscriptions;
create policy "own subscriptions" on public.subscriptions for select using (auth.uid() = user_id);

-- 3. Usage Ledger (detailed per-action accounting)
create table if not exists public.usage_ledger (
    id bigint generated always as identity primary key,
    user_id uuid not null references public.users(id) on delete cascade,
    action_type text not null check (action_type in ('text_gen','content_plan','image_gen')),
    model text,
    units integer not null default 1,
    source text not null check (source in ('subscription','credits','lead_magnet')),
    metadata jsonb,
    created_at timestamptz not null default now()
);

create index if not exists usage_ledger_user_idx on public.usage_ledger(user_id, created_at desc);
create index if not exists usage_ledger_action_idx on public.usage_ledger(action_type, created_at desc);

alter table public.usage_ledger enable row level security;
drop policy if exists "own usage" on public.usage_ledger;
create policy "own usage" on public.usage_ledger for select using (auth.uid() = user_id);

-- 4. Payments (unified log for all Stars payments: subs + one-time packs)
create table if not exists public.payments (
    id bigint generated always as identity primary key,
    user_id uuid not null references public.users(id) on delete cascade,
    telegram_id bigint not null,
    telegram_payment_charge_id text not null unique,
    product_code text not null,
    amount_stars integer not null,
    status text not null default 'completed' check (status in ('completed','refunded','failed')),
    payload jsonb,
    created_at timestamptz not null default now()
);

create index if not exists payments_user_idx on public.payments(user_id, created_at desc);
create index if not exists payments_charge_idx on public.payments(telegram_payment_charge_id);

alter table public.payments enable row level security;
drop policy if exists "own payments" on public.payments;
create policy "own payments" on public.payments for select using (auth.uid() = user_id);

-- 5. Helper functions for v3.0 billing

-- Get or create user profile (for service role)
create or replace function public.get_or_create_user_profile(p_user_id uuid, p_email text default null)
returns public.users
language plpgsql
security definer
set search_path = public
as $$
declare
    rec public.users%rowtype;
begin
    select * into rec from public.users where id = p_user_id;
    if not found then
        insert into public.users (id, email) values (p_user_id, p_email)
        on conflict (id) do update set email = coalesce(excluded.email, public.users.email)
        returning * into rec;
    end if;
    return rec;
end;
$$;

-- Grant subscription tier (called on successful payment/webhook)
create or replace function public.grant_subscription(
    p_user_id uuid,
    p_tier text,
    p_stars_price integer,
    p_charge_id text,
    p_period_days integer default 30
) returns public.subscriptions
language plpgsql
security definer
set search_path = public
as $$
declare
    rec public.subscriptions%rowtype;
    period_start timestamptz := now();
    period_end timestamptz := now() + (p_period_days || ' days')::interval;
begin
    insert into public.subscriptions (user_id, tier, status, stars_price, telegram_charge_id, current_period_start, current_period_end, auto_renew)
    values (p_user_id, p_tier, 'active', p_stars_price, p_charge_id, period_start, period_end, true)
    on conflict (telegram_charge_id) do nothing
    returning * into rec;

    if not found then
        select * into rec from public.subscriptions where telegram_charge_id = p_charge_id;
    end if;

    update public.users set tier = p_tier, updated_at = now() where id = p_user_id;
    return rec;
end;
$$;

-- Cancel subscription (disable auto-renew)
create or replace function public.cancel_subscription(p_user_id uuid)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
    affected int;
begin
    update public.subscriptions
       set status = 'canceled', auto_renew = false, updated_at = now()
     where user_id = p_user_id and status = 'active';
    get diagnostics affected = row_count;
    if affected > 0 then
        update public.users set tier = 'free', updated_at = now() where id = p_user_id;
    end if;
    return affected > 0;
end;
$$;

-- Record payment (idempotent)
create or replace function public.record_payment(
    p_user_id uuid,
    p_telegram_id bigint,
    p_charge_id text,
    p_product_code text,
    p_amount_stars integer,
    p_payload jsonb default null
) returns public.payments
language plpgsql
security definer
set search_path = public
as $$
declare
    rec public.payments%rowtype;
begin
    insert into public.payments (user_id, telegram_id, telegram_payment_charge_id, product_code, amount_stars, status, payload)
    values (p_user_id, p_telegram_id, p_charge_id, p_product_code, p_amount_stars, 'completed', p_payload)
    on conflict (telegram_payment_charge_id) do nothing
    returning * into rec;

    if not found then
        select * into rec from public.payments where telegram_payment_charge_id = p_charge_id;
    end if;
    return rec;
end;
$$;

-- Refund payment
create or replace function public.refund_payment(p_charge_id text)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
    affected int;
begin
    update public.payments set status = 'refunded' where telegram_payment_charge_id = p_charge_id and status = 'completed';
    get diagnostics affected = row_count;
    return affected > 0;
end;
$$;

-- Log usage (atomic)
create or replace function public.log_usage(
    p_user_id uuid,
    p_action_type text,
    p_model text default null,
    p_units integer default 1,
    p_source text default null,
    p_metadata jsonb default null
) returns public.usage_ledger
language plpgsql
security definer
set search_path = public
as $$
declare
    rec public.usage_ledger%rowtype;
begin
    insert into public.usage_ledger (user_id, action_type, model, units, source, metadata)
    values (p_user_id, p_action_type, p_model, p_units, p_source, p_metadata)
    returning * into rec;
    return rec;
end;
$$;

-- Get usage stats for current period (30 days)
create or replace function public.get_usage_stats(p_user_id uuid, p_days integer default 30)
returns table (action_type text, total_units bigint, by_model jsonb)
language plpgsql
security definer
set search_path = public
as $$
begin
    return query
    select
        ul.action_type,
        sum(ul.units)::bigint as total_units,
        jsonb_object_agg(ul.model, sum(ul.units)) as by_model
    from public.usage_ledger ul
    where ul.user_id = p_user_id
      and ul.created_at >= now() - (p_days || ' days')::interval
    group by ul.action_type;
end;
$$;

-- Generate link_code for Telegram binding
create or replace function public.generate_link_code(p_user_id uuid)
returns text
language plpgsql
security definer
set search_path = public
as $$
declare
    code text;
begin
    code := 'link_' || encode(gen_random_bytes(16), 'hex');
    update public.users set link_code = code, updated_at = now() where id = p_user_id;
    return code;
end;
$$;

-- Verify and consume link_code (called by bot on /start link_<code>)
create or replace function public.consume_link_code(p_code text, p_telegram_id bigint, p_username text default null)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
    v_user_id uuid;
begin
    select id into v_user_id from public.users where link_code = p_code;
    if not found then
        return null;
    end if;

    insert into public.telegram_links (telegram_id, user_id, username)
    values (p_telegram_id, v_user_id, p_username)
    on conflict (telegram_id) do update set user_id = excluded.user_id, username = excluded.username;

    update public.users set link_code = null, updated_at = now() where id = v_user_id;
    return v_user_id;
end;
$$;

-- 6. Grants for service_role
grant usage on schema public to service_role;
grant all privileges on all tables in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;
grant execute on all functions in schema public to service_role;

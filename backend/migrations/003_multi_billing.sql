-- VYUD Publisher v3.x — multi-provider billing (web card / manual invoice / stars)
-- Prerequisite: 002_v3_monetization.sql (creates public.payments).
-- Idempotent: safe to re-run.

-- 0. Make stars-only columns compatible with web/manual payments
alter table public.payments alter column telegram_id drop not null;
alter table public.payments alter column telegram_payment_charge_id drop not null;

do $$
begin
    if exists (
        select 1 from pg_constraint
        where conname = 'payments_status_check' and conrelid = 'public.payments'::regclass
    ) then
        alter table public.payments drop constraint payments_status_check;
    end if;
end $$;

alter table public.payments
    add constraint payments_status_check
    check (status in ('completed','refunded','failed','pending'));

-- 1. Multi-provider columns on public.payments
alter table public.payments add column if not exists provider text not null default 'telegram_stars';
alter table public.payments add column if not exists currency text;
alter table public.payments add column if not exists amount bigint;
alter table public.payments add column if not exists external_payment_id text;
alter table public.payments add column if not exists receipt_url text;
alter table public.payments add column if not exists comment text;
alter table public.payments add column if not exists updated_at timestamptz not null default now();

-- 2. Idempotency: one payment per external id
create unique index if not exists payments_external_payment_id_uidx
    on public.payments (external_payment_id)
    where external_payment_id is not null;

-- 3. Backfill existing stars payments
update public.payments
set provider = 'telegram_stars',
    currency = coalesce(currency, 'XTR'),
    amount = coalesce(amount, amount_stars::bigint),
    external_payment_id = coalesce(external_payment_id, 'xtr_' || telegram_payment_charge_id)
where provider = 'telegram_stars' and currency is null;

-- 4. Helpful index for admin queue of pending manual invoices
create index if not exists payments_status_idx on public.payments (status);


-- amount_stars/payload compatibility for web payments
alter table public.payments alter column amount_stars drop not null;
alter table public.payments alter column amount_stars set default 0;
alter table public.payments alter column payload set default {};

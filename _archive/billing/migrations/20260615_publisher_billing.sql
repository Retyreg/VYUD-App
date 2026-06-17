-- =====================================================================
-- VYUD Publisher billing v3.0 — applied to project VyudAI (vdduyndldbetdhwtilks)
-- on 2026-06-15. Additive & non-breaking to the shared ecosystem DB.
-- Reuses existing tables: users_credits, payments_log, generation_logs.
-- =====================================================================

-- 1) Idempotency + lifecycle ------------------------------------------------
CREATE UNIQUE INDEX IF NOT EXISTS uniq_payments_telegram_payment_id
  ON public.payments_log (telegram_payment_id)
  WHERE telegram_payment_id IS NOT NULL;

ALTER TABLE public.payments_log
  ADD COLUMN IF NOT EXISTS status varchar NOT NULL DEFAULT 'paid',
  ADD COLUMN IF NOT EXISTS refunded_at timestamptz;

ALTER TABLE public.users_credits
  ADD COLUMN IF NOT EXISTS tg_subscription_charge_id varchar,
  ADD COLUMN IF NOT EXISTS subscription_is_recurring boolean DEFAULT false;

CREATE INDEX IF NOT EXISTS idx_gen_tg_type_created
  ON public.generation_logs (telegram_id, generation_type, created_at);

-- 2) Atomic, idempotent money functions ------------------------------------
-- (full bodies: apply_stars_payment, consume_credits, refund_stars_payment)
-- See repo for canonical definitions; created with SECURITY DEFINER + fixed search_path.

-- 3) SECURITY: lock RPC down to the backend (service_role) only -------------
REVOKE ALL ON FUNCTION public.apply_stars_payment(bigint, varchar, varchar, int, varchar, int, varchar, int, boolean) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.consume_credits(bigint, int) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.refund_stars_payment(varchar) FROM PUBLIC, anon, authenticated;

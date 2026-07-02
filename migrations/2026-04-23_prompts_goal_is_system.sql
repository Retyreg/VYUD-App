-- Migration: 2026-04-23 — Prompts: add goal, is_system; Posts: add prompt_id, generation_context
-- Run manually in Supabase SQL Editor (project: vdduyndldbetdhwtilks)
-- Safe: all ADD COLUMN IF NOT EXISTS, no data loss

-- ── Table: prompts ─────────────────────────────────────────────────────────

-- Post goal (used to filter prompts by intent)
ALTER TABLE prompts ADD COLUMN IF NOT EXISTS goal TEXT NULL;

-- System prompt flag (shipped out of the box, read-only in UI)
ALTER TABLE prompts ADD COLUMN IF NOT EXISTS is_system BOOLEAN NOT NULL DEFAULT FALSE;

-- Mark existing default prompts as system prompts
UPDATE prompts SET is_system = TRUE WHERE is_default = TRUE;

-- Rename type 'tone' → 'author_style' (conceptual rename, same rows)
UPDATE prompts SET type = 'author_style' WHERE type = 'tone';

-- ── Table: posts ───────────────────────────────────────────────────────────

-- Which prompt template was used for generation (traceability)
ALTER TABLE posts ADD COLUMN IF NOT EXISTS prompt_id UUID NULL REFERENCES prompts(id) ON DELETE SET NULL;

-- Generation context snapshot (topic, audience, goal, etc.)
ALTER TABLE posts ADD COLUMN IF NOT EXISTS generation_context JSONB NULL;

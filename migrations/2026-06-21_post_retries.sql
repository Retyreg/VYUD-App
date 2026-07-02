-- Migration: 2026-06-21 — Posts: retry state machine columns
-- Run manually in Supabase SQL Editor (project: vdduyndldbetdhwtilks)
-- Safe: all ADD COLUMN IF NOT EXISTS / CREATE INDEX IF NOT EXISTS, no data loss
--
-- Backs the scheduler's retry state machine:
--   scheduled → publishing → published
--                         ↓
--                       failed (retry_count < MAX_RETRIES)
--                         ↓
--                       retrying → publishing → published
--                                            ↓
--                                          failed (terminal)

-- Attempts made so far (0 on a fresh post). Bumped by the scheduler on failure.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS retry_count INTEGER NOT NULL DEFAULT 0;

-- When the next retry becomes due (NULL when not retrying / terminal).
ALTER TABLE posts ADD COLUMN IF NOT EXISTS next_retry_at TIMESTAMPTZ NULL;

-- Last failure reason, surfaced in the UI so a silent autopost failure is visible.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS last_error TEXT NULL;

-- Index for the scheduler's "due posts" scan (status + scheduled_at).
CREATE INDEX IF NOT EXISTS posts_due_idx ON posts (status, scheduled_at);

-- Index for the retrying-and-due branch (status + next_retry_at).
CREATE INDEX IF NOT EXISTS posts_retry_idx ON posts (status, next_retry_at);

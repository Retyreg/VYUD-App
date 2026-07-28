-- Migration: 2026-07-28 — file attachments for posts (Telegram sendDocument)
-- Run manually in Supabase SQL Editor (project: vdduyndldbetdhwtilks)
-- Safe: ADD COLUMN IF NOT EXISTS, nullable, no data loss
--
-- Why: posts could carry text + one image only. A post that says "промт —
-- файлом в следующем сообщении" then had to be finished by hand, dropping the
-- file into the channel manually after publishing. This column stores the
-- files to send alongside the post so publishing is one operation again.
--
-- Shape: JSON array of {"url": "<public storage url>", "filename": "<display
-- name>", "size": <bytes>}. NULL / [] means no attachments (the old behaviour).
-- Telegram sends each one as a separate sendDocument message replying to the
-- main post; other platforms ignore the field.

ALTER TABLE posts ADD COLUMN IF NOT EXISTS attachments JSONB NULL;

COMMENT ON COLUMN posts.attachments IS
  'Files sent alongside the post, as [{"url","filename","size"}]. Telegram '
  'posts them as sendDocument messages replying to the main message; other '
  'platforms ignore this. NULL/[] = no attachments.';

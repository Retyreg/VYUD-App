-- Migration: 2026-06-30 — VK image posting: optional user token for uploads
-- Run manually in Supabase SQL Editor (project: vdduyndldbetdhwtilks)
-- Safe: ADD COLUMN IF NOT EXISTS, nullable, no data loss
--
-- Why: a VK *community* access token can post text to a community wall but
-- cannot call photos.getWallUploadServer / saveWallPhoto — VK rejects those with
-- error 27 "Group authorization failed: method is unavailable with group auth"
-- even when the token has the Photos permission (VKCOM/vk-api-schema#242). So a
-- VK *user* token (admin of the community) is required for image uploads.
--
-- This column stores that optional, encrypted user token. It is used ONLY for
-- the photo-upload chain; wall.post keeps using the community token in `token`.
-- NULL means image posts are unavailable for that community until a user token
-- is added (text posts keep working).

ALTER TABLE publisher_accounts ADD COLUMN IF NOT EXISTS upload_token TEXT NULL;

COMMENT ON COLUMN publisher_accounts.upload_token IS
  'Encrypted VK user token used only for the photo-upload chain (community '
  'tokens cannot call photos.getWallUploadServer). NULL = image posts disabled.';

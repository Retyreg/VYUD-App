-- Preserve post history (and its analytics) when a channel is disconnected.
--
-- posts.account_id -> publisher_accounts(id) was ON DELETE CASCADE, so deleting
-- a publisher_accounts row wiped every post ever sent to that channel — and,
-- because analytics.post_id -> posts(id) is itself ON DELETE CASCADE, the
-- post's analytics rows went with it. A user disconnecting a channel silently
-- destroyed their published history and metrics.
--
-- Switch to ON DELETE SET NULL: deleting an account clears the link, the post
-- (and its analytics) survive. Safe because:
--   * posts.account_id is already nullable;
--   * the app already tolerates NULL-account posts (they exist today) — the
--     scheduler only re-publishes status in (scheduled, retrying) and filters
--     out NULL account_id, and the manual publish path fails gracefully
--     (empty account -> provider error -> 'failed'), so an orphaned post is
--     never auto-published to the wrong channel.
--
-- Idempotent: drops the existing constraint (whatever its action) and re-adds
-- it with SET NULL. Run once against the production DB.

BEGIN;

ALTER TABLE posts DROP CONSTRAINT IF EXISTS posts_account_id_fkey;

ALTER TABLE posts
    ADD CONSTRAINT posts_account_id_fkey
    FOREIGN KEY (account_id)
    REFERENCES publisher_accounts (id)
    ON DELETE SET NULL;

COMMIT;

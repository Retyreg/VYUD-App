-- topics_migration.sql
-- Adds post_topics table for anti-repeat tracking by Managed Agent

CREATE TABLE IF NOT EXISTS post_topics (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    topic_slug      text NOT NULL,
    topic_title     text NOT NULL,
    category        text,
    used_at         timestamptz NOT NULL DEFAULT now(),
    post_ids        uuid[] DEFAULT '{}',
    user_id         uuid REFERENCES auth.users(id) ON DELETE CASCADE,
    UNIQUE (user_id, topic_slug)
);

CREATE INDEX IF NOT EXISTS ix_post_topics_user_used
    ON post_topics (user_id, used_at DESC);
CREATE INDEX IF NOT EXISTS ix_post_topics_category
    ON post_topics (category);

ALTER TABLE post_topics ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users see own topics" ON post_topics
    FOR ALL USING (auth.uid() = user_id);

-- Reels Studio: job table for the transcribe/render pipeline.
--
-- Status flow:
--   created       - row exists, client is uploading the source directly to Storage
--   uploaded      - source confirmed in Storage, waiting for the worker
--   transcribing  - worker claimed the job, faster-whisper is running
--   range         - transcript ready; waiting for user trim/hook/layout config
--   render_queued - user requested a render, waiting for the worker
--   rendering     - worker claimed the render, FFmpeg is running
--   done          - output MP4 + thumbnail are in Storage
--   failed        - terminal failure after retries (see error / retry_count)
--
-- The worker claims jobs atomically the same way the post scheduler does:
-- PATCH ... ?status=eq.<claimable> so exactly one claimer wins the row.

create table if not exists reel_jobs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    source_type text not null
        check (source_type in ('screen_recording', 'long_video')),
    -- Storage object key inside the post-media bucket (e.g. reels/<uid>/<job>/source.mp4)
    source_url text not null,
    duration_sec double precision,
    source_width integer,
    source_height integer,
    trim_start_sec double precision,
    trim_end_sec double precision,
    language text,
    -- {"language": ..., "segments": [{start, end, text, words: [{start, end, word}]}],
    --  "highlight": {"start": ..., "end": ...}}
    transcript jsonb,
    hook_text text,
    layout text not null default 'blur_pad'
        check (layout in ('crop', 'blur_pad')),
    caption_theme jsonb,
    music_url text,
    status text not null default 'created'
        check (status in ('created', 'uploaded', 'transcribing', 'range',
                          'render_queued', 'rendering', 'done', 'failed')),
    output_url text,
    thumbnail_url text,
    error text,
    retry_count integer not null default 0,
    post_id uuid references posts (id) on delete set null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists reel_jobs_status_idx on reel_jobs (status);
create index if not exists reel_jobs_user_created_idx on reel_jobs (user_id, created_at desc);

alter table reel_jobs enable row level security;

-- Owner-scoped access mirrors posts. The worker uses the service key and
-- bypasses RLS.
drop policy if exists reel_jobs_owner_select on reel_jobs;
create policy reel_jobs_owner_select on reel_jobs
    for select using (auth.uid() = user_id);

drop policy if exists reel_jobs_owner_insert on reel_jobs;
create policy reel_jobs_owner_insert on reel_jobs
    for insert with check (auth.uid() = user_id);

drop policy if exists reel_jobs_owner_update on reel_jobs;
create policy reel_jobs_owner_update on reel_jobs
    for update using (auth.uid() = user_id);

drop policy if exists reel_jobs_owner_delete on reel_jobs;
create policy reel_jobs_owner_delete on reel_jobs
    for delete using (auth.uid() = user_id);

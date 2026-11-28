-- supabase/schema.sql
-- ============================================================
-- Run this ONCE in the Supabase SQL Editor.
-- Steps:
--   1. Open your project at https://app.supabase.com
--   2. Click "SQL Editor" in the left menu
--   3. Click "New query"
--   4. Paste this entire file
--   5. Click "Run" (or Ctrl+Enter)
--   6. Expected result: "Success. No rows returned."
--   7. Go to Table Editor and confirm the "films" table is there.
-- Do NOT run this file from Python.
-- ============================================================

-- Enable pgcrypto (usually already enabled on Supabase)
create extension if not exists pgcrypto;

-- ============================================================
-- TABLE: films
-- ============================================================
create table if not exists films (
  id               bigserial    primary key,
  tmdb_id          integer      not null unique,
  title            text         not null,
  original_title   text,
  release_year     smallint,
  poster_path      text,
  backdrop_path    text,
  overview         text,
  genres           jsonb,         -- e.g. [{"id": 28, "name": "Action"}, ...]
  keywords         jsonb,         -- e.g. [{"id": 1,  "name": "time travel"}, ...]
  vote_average     numeric(4,2),
  vote_count       integer,
  runtime          smallint,
  director         text,
  director_tmdb_id integer,
  cast_top15       jsonb,         -- [{"name": "...", "tmdb_person_id": 123, "character": "..."}, ...]
  crew_key         jsonb,         -- [{"name": "...", "tmdb_person_id": 456, "job": "..."}, ...]
  budget           bigint,        -- 0 means "unknown" in TMDB
  revenue          bigint,        -- 0 means "unknown" in TMDB
  imported_at      timestamptz    default now()
);

-- ============================================================
-- INDEXES
-- These make home-page row queries fast even with 10,000+ films.
-- ============================================================

-- release_year: used for decade rows and year-range filters
create index if not exists idx_films_release_year on films (release_year);

-- vote_average DESC: used for "Top rated classics" row
create index if not exists idx_films_vote_average on films (vote_average desc);

-- vote_count DESC: used for "Most voted" row and import sorting
create index if not exists idx_films_vote_count   on films (vote_count desc);

-- GIN index: lets PostgreSQL search inside the genres JSONB array efficiently
-- Example query: WHERE genres @> '[{"name":"Horror"}]'
create index if not exists idx_films_genres       on films using gin (genres);

-- ============================================================
-- ROW LEVEL SECURITY
-- Films are public read. Only the service role (import script) can write.
-- The service role bypasses RLS by default in Supabase —
-- no explicit write policy is needed for it.
-- ============================================================
alter table films enable row level security;

-- Anyone (visitors, logged-out users) can read all films
create policy "films_public_read"
  on films for select
  using (true);

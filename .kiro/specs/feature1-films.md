# Spec — Feature 1: Film Data and Netflix-Style Pages

**Status:** approved (Tasks 0–6)  
**Last updated:** Phase 2 — revision 1

---

## 1. Goal

Import a large catalog of classic films from TMDB into Supabase, then display them
on a Netflix-inspired website: a home page with horizontal scrolling rows, a search
page, and a detail page for each film.

No AI. No live TMDB calls when a user opens a page. All data is pre-imported.

---

## 2. Expected catalog size

TMDB contains films going back to the silent era. With the filters
`release_date.lte=1999-12-31` and `vote_count.gte=500`, the discover endpoint
returns multiple pages of results.

NOT SURE of the exact count — the import script will print the real number after
running. Based on general knowledge of TMDB, the estimate is roughly **5,000 to
15,000 films**, but this must be confirmed by the script output. If the result is
below 200 films, something is wrong with the filters — see Task 4 for the fix.

---

## 3. Estimated database size vs Supabase free plan

Each film row stores: ids, text fields, one JSON column for cast (top 15),
one JSON column for crew, two path strings, two integers, two floats.
Rough estimate per row: ~3–5 KB including JSON.

At 10,000 films: ~30–50 MB of data.

Supabase free plan database limit: NOT SURE of the exact current limit.
I must verify on the official page: https://supabase.com/pricing
The commonly cited figure is 500 MB for the free plan, which would be more than
enough, but confirm before importing.

---

## 4. TMDB endpoints used

| Purpose | Endpoint |
|---------|----------|
| Paginated list of classic films | `GET /3/discover/movie` |
| Full detail + credits + keywords in one call | `GET /3/movie/{id}?append_to_response=credits,keywords` |
| (Test only) Search by title | `GET /3/search/movie` |

Base URL: `https://api.themoviedb.org`  
Auth: query parameter `api_key={TMDB_API_KEY}` (v3 key).

The `append_to_response` parameter is documented in the TMDB API docs under
"Append to Response". It lets you get credits and keywords in the same HTTP
request as the film detail, reducing the number of calls by two thirds.

NOT SURE whether `append_to_response=credits,keywords` works exactly as described
above for all films — the import script will log a warning if any field is missing.

TMDB rate limit: NOT SURE of the exact limit on the free plan.
I must verify on the official page: https://developer.themoviedb.org/docs/rate-limiting
A safe default is to add a 0.25-second pause between detail calls (`time.sleep(0.25)`).

TMDB attribution rule: the app must display the TMDB logo and this exact notice
in the footer of every page:
> "This product uses the TMDB API but is not endorsed or certified by TMDB."
Source: https://developer.themoviedb.org/docs/attribution — verify the exact
required wording on that page before launch.

---

## 5. Database schema

Run the following SQL in the **Supabase SQL Editor** (Project → SQL Editor → New query).
You cannot create tables from the app — your keys do not have DDL permission.

```sql
-- supabase/schema.sql
-- Run this once in the Supabase SQL Editor.
-- Do NOT run this file from Python.

-- Enable the pgcrypto extension (needed for gen_random_uuid, usually already on)
create extension if not exists pgcrypto;

-- ============================================================
-- TABLE: films
-- ============================================================
create table if not exists films (
  id               bigserial primary key,
  tmdb_id          integer not null unique,
  title            text    not null,
  original_title   text,
  release_year     smallint,
  poster_path      text,
  backdrop_path    text,
  overview         text,
  genres           jsonb,      -- e.g. [{"id": 28, "name": "Action"}, ...]
  keywords         jsonb,      -- e.g. [{"id": 1, "name": "time travel"}, ...]
  vote_average     numeric(4,2),
  vote_count       integer,
  runtime          smallint,
  director         text,
  director_tmdb_id integer,
  cast_top15       jsonb,      -- [{name, tmdb_person_id, character}, ...]
  crew_key         jsonb,      -- [{name, tmdb_person_id, job}, ...]
  budget           bigint,     -- may be 0 (unknown) in TMDB
  revenue          bigint,     -- may be 0 (unknown) in TMDB
  imported_at      timestamptz default now()
);

-- Indexes for fast filtering and sorting on the home page rows
-- release_year: used for decade rows and year-range filters
create index if not exists idx_films_release_year  on films (release_year);
-- vote_average DESC: used for "Top rated classics" row
create index if not exists idx_films_vote_average  on films (vote_average desc);
-- vote_count DESC: used for "Most voted" row and import sorting
create index if not exists idx_films_vote_count    on films (vote_count desc);
-- GIN index: lets PostgreSQL search inside the genres JSONB array efficiently
-- e.g. WHERE genres @> '[{"name":"Horror"}]'
create index if not exists idx_films_genres        on films using gin (genres);

-- ============================================================
-- ROW LEVEL SECURITY
-- Films are public read. Only the import script (service role) can write.
-- ============================================================
alter table films enable row level security;

-- Anyone (including visitors) can read films
create policy "films_public_read"
  on films for select
  using (true);

-- Only the service role can insert/update/delete
-- (The service role bypasses RLS by default in Supabase.
--  No explicit write policy is needed for the service role.)
```

**How to run this:**
1. Open your Supabase project at https://app.supabase.com
2. Click **SQL Editor** in the left menu.
3. Click **New query**.
4. Paste the entire block above.
5. Click **Run** (or press Ctrl+Enter).
6. You should see "Success. No rows returned."
7. Go to **Table Editor** and confirm the `films` table appears.

---

## 6. Supabase client initialization

Two clients are used in the Python code. This is explained in `tech.md` and
implemented in `app/db.py`:

```python
# app/db.py
import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

_url  = os.getenv("SUPABASE_URL")
_anon = os.getenv("SUPABASE_ANON_KEY")          # sb_publishable_... key
_svc  = os.getenv("SUPABASE_SERVICE_ROLE_KEY")  # sb_secret_... key

# Used in route handlers (read-only public data)
supabase_public: Client = create_client(_url, _anon)

# Used ONLY in import scripts and admin server-side operations
supabase_admin: Client  = create_client(_url, _svc)
```

The `supabase` Python package version 2.x accepts both the old `anon` key format
and the new `sb_publishable_...` / `sb_secret_...` format.
NOT SURE if any extra initialization step is needed for the new key format —
verify on https://supabase.com/docs/reference/python/initializing if the
`check_keys.py` script reports an error.

---

## 7. Interface design

### Theme
Dark background (`#0a0a0a`), white text, red accent (`#e50914` — a generic
cinema red, not Netflix's brand color). No Netflix logos, names, or branding.

### Home page layout

```
┌──────────────────────────────────────────────────────┐
│  [Logo: RESURRECT]          [Search bar]   [Login]   │  ← navbar
├──────────────────────────────────────────────────────┤
│                                                       │
│   BIG FEATURED FILM (backdrop image, full width)     │  ← hero
│   Title  |  Year  |  Short overview                  │
│   [View film]                                        │
│                                                       │
├──────────────────────────────────────────────────────┤
│  Top rated classics  ›                               │  ← row
│  [card][card][card][card][card]  →                   │
├──────────────────────────────────────────────────────┤
│  Most voted  ›                                       │
│  [card][card][card][card][card]  →                   │
├──────────────────────────────────────────────────────┤
│  Horror  ›                                           │
│  [card][card][card][card][card]  →                   │
├──────────────────────────────────────────────────────┤
│  ... (one row per genre, one row per decade)         │
├──────────────────────────────────────────────────────┤
│  FOOTER: TMDB logo + attribution + honesty notice    │
└──────────────────────────────────────────────────────┘
```

Each row loads **20 films** via a FastAPI JSON endpoint.
The "›" link opens a "see all" page for that category with pagination (20 per page).

### Film card
- Poster image (w500 URL built at render time)
- Title below the poster
- Hover effect: slight scale up + dark overlay with the year

### Film detail page
All stored data: title, original title, year, runtime, genres, overview,
vote average, vote count, director, top 15 cast, key crew, keywords,
poster (large), backdrop (hero at top).
Budget and revenue: show the value if > 0, otherwise show "not available".

### Search
A search bar in the navbar sends a GET request to `/search?q=...`.
The backend queries Supabase with `ilike` on the title field.
Results are shown as a grid of cards.
Filters: year range, genre (dropdown), minimum score (slider). All optional.

### Responsive design
CSS media queries. On a phone:
- Navbar: logo + hamburger menu.
- Hero: smaller height.
- Rows: horizontal scroll with touch swipe (`overflow-x: scroll`).
- Cards: smaller width (~140px).

---

## 8. Image URL construction

Images are never stored in the database. The path (e.g. `/abc123.jpg`) is stored.
Full URLs are built in the Jinja2 template or in a Python helper:

| Use | Base URL | Size |
|-----|----------|------|
| Card poster | `https://image.tmdb.org/t/p/w342` | w342 |
| Detail page poster | `https://image.tmdb.org/t/p/w500` | w500 |
| Hero backdrop | `https://image.tmdb.org/t/p/w1280` | w1280 |

If a film has no poster path, show a placeholder image (a dark grey rectangle
with the title).

---

## 9. TMDB logo — how it gets into the project

The TMDB attribution rules require their logo to appear in the footer of every page.
You must download the logo file yourself (Kiro cannot download binary files from
external URLs). Here are the exact steps:

1. Go to https://www.themoviedb.org/about/logos-attribution
   (verify this URL — it is the official TMDB logos page).
2. Download the logo file they provide for third-party use. It is usually a PNG
   called something like `tmdb_logo.png` or similar.
3. Save it to: `app/static/images/tmdb_logo.png`
   (create the `images/` subfolder if it does not exist yet).
4. The footer template will reference it as `/static/images/tmdb_logo.png`.

**What Kiro will do:** the HTML template will already contain the correct
`<img src="/static/images/tmdb_logo.png" alt="TMDB Logo">` tag and the
attribution text. If the file is missing, the browser will show a broken image —
that is your reminder to download it.

**Attribution text to show next to the logo in the footer (verify exact wording
at https://developer.themoviedb.org/docs/attribution before submitting):**
> "This product uses the TMDB API but is not endorsed or certified by TMDB."

---

## 10. Tasks (ordered, each with a test)

---

### Task 0 — Check keys (do this first)

**File:** `scripts/check_keys.py`

**What it does:**
Loads `.env` and prints "found" or "missing" for each key.
Never prints the key value.

**Test:** Run `python scripts/check_keys.py`.
Expected output:
```
TMDB_API_KEY .............. found
TMDB_READ_ACCESS_TOKEN .... found
SUPABASE_URL .............. found
SUPABASE_ANON_KEY ......... found
SUPABASE_SERVICE_ROLE_KEY . found
```
If any key shows "missing", stop and add it to `.env` before continuing.

---

### Task 1 — Config file

**File:** `app/config.py`

**What it does:**
Defines the two values that control the catalog size.

```python
CLASSIC_BEFORE_YEAR = 2000   # import films released strictly before this year
MIN_VOTE_COUNT      = 500    # skip films with fewer votes than this
```

**Test:** `python -c "from app.config import CLASSIC_BEFORE_YEAR, MIN_VOTE_COUNT; print(CLASSIC_BEFORE_YEAR, MIN_VOTE_COUNT)"`
Expected: `2000 500`

---

### Task 2 — Supabase schema

**File:** `supabase/schema.sql`

**What it does:**
Contains the full SQL from Section 5 above.

**Test:** Run it in the Supabase SQL Editor (see Section 5 step by step).
Then go to Table Editor and confirm the `films` table is there with the correct columns.

---

### Task 3 — Database client module

**File:** `app/db.py`

**What it does:**
Creates `supabase_public` and `supabase_admin` as described in Section 6.

**Test:** `python -c "from app.db import supabase_public, supabase_admin; print('clients ok')`
Expected: `clients ok` (no error, no key printed).

---

### Task 4 — TMDB test fetch (one film)

**File:** `scripts/test_tmdb_one_film.py`

**What it does:**
Fetches the detail of ONE famous film released before 2000:
*The Shawshank Redemption* (TMDB id: 278).
Uses `append_to_response=credits,keywords`.
Prints the title, release year, director name, and number of cast members.
Never prints the API key.

**Test:** Run `python scripts/test_tmdb_one_film.py`.
Expected output (approximate):
```
Title : The Shawshank Redemption
Year  : 1994
Director: Frank Darabont
Cast members returned: 46
Keywords returned: 12
```
If you get a 401 error: the TMDB_API_KEY in .env is wrong or missing.
If you get a 404 error: the TMDB id 278 may have changed — try id 240 (The Godfather Part II).

---

### Task 5 — Import script

**File:** `scripts/import_films.py`

**`--limit N` option (for testing):**
Run `python scripts/import_films.py --limit 50` to import only the first 50 films
(the 50 most-voted classics). Use this for a quick test before the full import.
When `--limit` is not given, the script imports everything.

**What it does, step by step:**

1. Reads `CLASSIC_BEFORE_YEAR` and `MIN_VOTE_COUNT` from `app/config.py`.
2. Calls `GET /3/discover/movie` with these parameters:
   - `sort_by=vote_count.desc`
   - `vote_count.gte={MIN_VOTE_COUNT}`
   - `primary_release_date.lte={CLASSIC_BEFORE_YEAR - 1}-12-31`
   - `page=1` (then increments through all pages)
3. For each film id from discover, checks if `tmdb_id` already exists in
   Supabase (`films` table). If it exists, skips it (no duplicate).
4. Fetches `GET /3/movie/{id}?append_to_response=credits,keywords`.
5. Extracts and stores:
   - `tmdb_id`, `title`, `original_title`, `release_year` (year part of release_date)
   - `poster_path`, `backdrop_path`
   - `overview`
   - `genres` (list of `{id, name}`)
   - `keywords` (from `keywords.keywords`, list of `{id, name}`)
   - `vote_average`, `vote_count`, `runtime`
   - `director` and `director_tmdb_id` (from crew where job == "Director", first match)
   - `cast_top15`: first 15 items from `credits.cast`, keeping `name`, `id` (as `tmdb_person_id`), `character`
   - `crew_key`: from `credits.crew`, keeping only these jobs:
     Screenplay, Producer, Director of Photography, Original Music Composer,
     Editor, Production Design, Costume Design, Visual Effects Supervisor.
     Keep `name`, `id` (as `tmdb_person_id`), `job`.
   - `budget`, `revenue` (store as-is; 0 means unknown in TMDB)
6. Inserts the row into Supabase using `supabase_admin` (service role key).
7. Prints progress every 100 films: `Imported 100 / ~8000 films...`
8. Sleeps 0.25 seconds between each detail call to respect rate limits.
9. Handles errors: if a detail call fails (network, 429, etc.), logs the film id
   and continues with the next one. Never crashes the whole import.
10. At the end, prints: `Import complete. Total films in database: XXXX`

**Resume / no duplicates:**
The script checks `tmdb_id` before inserting. If you stop and restart, it skips
films already in the database and continues from where it left off.

**Test after the import:**
Run `scripts/verify_import.py` (Task 6).

---

### Task 6 — Import verification script

**File:** `scripts/verify_import.py`

**What it does:**
1. Counts all rows in the `films` table and prints the number.
2. If fewer than 200: prints "WARNING: fewer than 200 films imported.
   Check that CLASSIC_BEFORE_YEAR=2000 and MIN_VOTE_COUNT=500 in app/config.py."
3. Fetches 10 random rows and prints for each: title, release year, poster URL
   (built from poster_path using the w342 base URL).

**Test:** Run `python scripts/verify_import.py`.
Check the 10 poster URLs manually in a browser — they should show real film posters.

---

### Task 7 — FastAPI app skeleton

**File:** `app/main.py`

**What it does:**
Creates the FastAPI app, mounts static files, registers routers.
One route: `GET /` returns the home page (Jinja2 template, no data yet).

**Test:** Run `uvicorn app.main:app --reload`.
Open `http://localhost:8000` in a browser. You should see a plain dark page
with the title "Resurrect".

---

### Task 8 — Home page data and rows

**File:** `app/routers/films.py` and `app/templates/index.html`

**What it does:**
The home page route queries Supabase for:
- 1 featured film (highest backdrop quality — a film with a backdrop_path, high vote_average)
- 20 films per row for these categories:
  - "Top rated classics" — sorted by vote_average desc
  - "Most voted" — sorted by vote_count desc
  - Per genre: Horror, Science Fiction, Drama, Comedy, Thriller, Romance, Animation
    (filter: genres JSON contains the genre name)
  - Per decade: 1990s (1990–1999), 1980s (1980–1989), 1970s (1970–1979),
    1960s and older (before 1970)

Each row is loaded by a separate FastAPI JSON endpoint (e.g. `GET /api/rows/genre/Horror`)
so the home page HTML loads fast and rows fill in after.

**Test:** Home page loads in under 3 seconds. All rows show film cards with posters.

---

### Task 9 — Film detail page

**File:** `app/routers/films.py` (add route) and `app/templates/film_detail.html`

**What it does:**
`GET /film/{tmdb_id}` fetches the film from Supabase and renders a detail page
with all stored fields, the hero backdrop, poster, cast list, crew list, genres,
keywords. Budget and revenue: show value if > 0, otherwise "not available".

**Test:** Click any card on the home page. The detail page shows the correct film.

---

### Task 10 — Search page

**File:** `app/routers/films.py` (add route) and `app/templates/search.html`

**What it does:**
`GET /search?q=TEXT&genre=GENRE&year_from=YEAR&year_to=YEAR`
Queries Supabase with `ilike` on title for the text, plus optional filters.
Returns a grid of film cards. Pagination: 20 per page, "next" / "previous" links.

**Test:** Search for "godfather". Result includes The Godfather. Filter by genre
"Drama" narrows the results correctly.

---

### Task 11 — "See all" page per category

**File:** `app/routers/films.py` and `app/templates/category.html`

**What it does:**
`GET /category/{slug}?page=1` (e.g. `/category/horror`, `/category/1980s`)
Shows all films in that category, 20 per page, with "previous / next" links.

**Test:** Click "›" on any home page row. The see-all page loads the correct films.

---

### Task 12 — Static assets and CSS

**File:** `app/templates/static/style.css` and layout template `app/templates/base.html`

**What it does:**
- Dark theme: `background: #0a0a0a`, `color: #ffffff`, accent `#e50914`
- Navbar: logo left, search bar center, login link right
- Hero: full-width backdrop, gradient overlay, title + overview + button
- Row: horizontal scroll, `display: flex`, `overflow-x: auto`, hidden scrollbar on desktop
- Card: fixed width (~180px), poster image, title below, hover scale + overlay
- Footer: TMDB logo + attribution text + honesty notice
- Media queries for phone screens

**Test:** Open the home page on a phone screen (or use browser dev tools → mobile view).
All rows scroll sideways with touch. The hero is visible. The footer shows the notices.

---

## 11. What you must do by hand

| # | Action | When |
|---|--------|------|
| 1 | Create a TMDB account and request an API key at themoviedb.org | Before Task 0 |
| 2 | Create a Supabase project at supabase.com | Before Task 0 |
| 3 | Copy the Supabase URL, anon key, and service role key into `.env` | Before Task 0 |
| 4 | Copy the TMDB API key into `.env` | Before Task 0 |
| 5 | Run `supabase/schema.sql` in the Supabase SQL Editor (see Section 5) | Before Task 5 |
| 6 | Replace `[YOUR NAME]` in `LICENSE` with your real name | Before submitting |
| 7 | Verify the exact TMDB attribution wording at https://developer.themoviedb.org/docs/attribution | Before submitting |
| 8 | Verify the Supabase free plan storage limit at https://supabase.com/pricing | Before Task 5 |
| 9 | Download the TMDB logo PNG and save it to `app/static/images/tmdb_logo.png` (see Section 9) | Before Tasks 7–12 |
| 10 | Install git (not currently found on this machine) | As soon as possible |
| 11 | Install dependencies: `pip install -r requirements.txt` | Before Task 0 |

---

## 12. Git status note

Git is not installed on this machine (the `git` command was not found).
You must install Git from https://git-scm.com/download/win before you can
commit the `.kiro` folder and push to GitHub.
Once installed, run `git init` in the workspace root if the folder is not
already a repository.

`.env` is already in `.gitignore`.
`.kiro` is NOT in `.gitignore` — it will be committed as required.

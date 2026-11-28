# Tech — Resurrect

## Stack

| Layer       | Choice |
|-------------|--------|
| Language    | Python 3.13 |
| Web framework | FastAPI with Jinja2 templates |
| Database    | Supabase (PostgreSQL) |
| Auth        | Supabase Auth |
| Film data   | TMDB API v3 |
| Frontend    | HTML + CSS + a little JavaScript inside Jinja2 templates. No heavy framework. |
| PDF         | reportlab (if time allows) |

## Folder structure

```
PROJET KIRO/
├── app/                  # FastAPI application
│   ├── main.py           # App entry point, routes
│   ├── config.py         # CLASSIC_BEFORE_YEAR, MIN_VOTE_COUNT, and other constants
│   ├── db.py             # Supabase client initialization
│   ├── routers/          # One file per feature group
│   └── templates/        # Jinja2 HTML templates
│       └── static/       # CSS, JS, images
├── scripts/              # One-off scripts (import, tests)
│   ├── import_films.py   # TMDB import script
│   └── check_keys.py     # Key presence check (never prints key values)
├── supabase/
│   └── schema.sql        # Full SQL to run in the Supabase SQL Editor
├── tests/                # Automated tests
├── .kiro/                # Kiro config — MUST be committed
├── .env                  # Secret keys — NEVER committed
├── .env.example          # Template with empty values — safe to commit
├── .gitignore            # Contains .env, does NOT contain .kiro
├── requirements.txt
├── README.md
└── LICENSE
```

## Config file

`app/config.py` contains all values that may need to change:

```python
CLASSIC_BEFORE_YEAR = 2000   # Films released strictly before this year
MIN_VOTE_COUNT = 500         # Minimum TMDB vote count to include a film
```

Change these two values to adjust the catalog without touching any other file.

## How API keys are read

All keys are read from environment variables using `python-dotenv`.
The `.env` file is loaded once at startup.

```python
import os
from dotenv import load_dotenv
load_dotenv()

TMDB_API_KEY = os.getenv("TMDB_API_KEY")           # TMDB v3 key
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY") # publishable key — safe for server-side reads
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")  # secret — import scripts only
```

## Key safety rules

- NEVER print, log, echo, copy or display any key value.
- To check a key is present, only print "found" or "missing".
- The service role key is used ONLY in server-side scripts (import_films.py).
- The service role key is NEVER sent to the browser or used in any route handler.
- `.env` is in `.gitignore`. It must never be committed.
- `.kiro/` is NOT in `.gitignore`. It must be committed (hackathon rule).

## Supabase client initialization

Two clients are used:

1. **Public client** (anon key) — used in FastAPI route handlers for reads.
2. **Admin client** (service role key) — used only in import scripts and admin operations.

```python
from supabase import create_client

# Public client — route handlers
supabase_public = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

# Admin client — import scripts only, never in browser-facing code
supabase_admin = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
```

Note: `SUPABASE_ANON_KEY` now holds the new publishable key (`sb_publishable_...`).
`SUPABASE_SERVICE_ROLE_KEY` holds the new secret key (`sb_secret_...`).
Both are passed to `create_client` exactly as above — the variable names in code
do not change, only the values in `.env`.

## TMDB image URLs

Images are NOT stored in the database. Only the path is stored (e.g. `/abc123.jpg`).
The full URL is built at display time:

```
https://image.tmdb.org/t/p/w500{poster_path}       # for cards
https://image.tmdb.org/t/p/w1280{backdrop_path}    # for the featured hero
https://image.tmdb.org/t/p/original{poster_path}   # for the detail page
```

## git rules

- `git push` is never run by Kiro. All pushes are done manually by the user.
- No command that sends data outside this computer is run, except TMDB API calls
  and Supabase API calls required by the current task.

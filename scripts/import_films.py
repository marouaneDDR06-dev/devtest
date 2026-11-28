"""
Task 5 — Import classic films from TMDB into Supabase.

Usage:
  python scripts/import_films.py            # full import (all matching films)
  python scripts/import_films.py --limit 50 # test: import only the first 50 films

Rules:
- Reads CLASSIC_BEFORE_YEAR and MIN_VOTE_COUNT from app/config.py.
- Uses the TMDB v3 discover endpoint with pagination.
- Fetches film detail + credits + keywords in one call (append_to_response).
- Checks for existing tmdb_id before inserting — safe to stop and restart.
- Sleeps 0.25 s between detail calls to respect TMDB rate limits.
- Never prints API key values.
- Logs errors per film and continues — never crashes the whole import.
"""

import os
import sys
import time
import argparse
import httpx
from dotenv import load_dotenv

# Allow running from the project root: python scripts/import_films.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

load_dotenv()

from app.config import CLASSIC_BEFORE_YEAR, MIN_VOTE_COUNT
from app.db import supabase_admin

# ── constants ────────────────────────────────────────────────────────────────
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
BASE_URL     = "https://api.themoviedb.org/3"
SLEEP_S      = 0.25   # pause between detail calls
PROGRESS_EVERY = 50   # print progress every N films

# Key crew jobs to keep (in addition to Director, stored separately)
KEY_CREW_JOBS = {
    "Screenplay",
    "Producer",
    "Director of Photography",
    "Original Music Composer",
    "Editor",
    "Production Design",
    "Costume Design",
    "Visual Effects Supervisor",
}

# ── helpers ───────────────────────────────────────────────────────────────────

def get_existing_tmdb_ids() -> set:
    """Return the set of tmdb_ids already in the database."""
    result = supabase_admin.table("films").select("tmdb_id").execute()
    return {row["tmdb_id"] for row in (result.data or [])}


def discover_page(page: int) -> dict:
    """Fetch one page of classic films from the discover endpoint."""
    url = f"{BASE_URL}/discover/movie"
    params = {
        "api_key": TMDB_API_KEY,
        "sort_by": "vote_count.desc",
        "vote_count.gte": MIN_VOTE_COUNT,
        "primary_release_date.lte": f"{CLASSIC_BEFORE_YEAR - 1}-12-31",
        "page": page,
    }
    resp = httpx.get(url, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


def fetch_film_detail(tmdb_id: int) -> dict | None:
    """Fetch full film detail + credits + keywords. Returns None on error."""
    url = f"{BASE_URL}/movie/{tmdb_id}"
    params = {
        "api_key": TMDB_API_KEY,
        "append_to_response": "credits,keywords",
    }
    try:
        resp = httpx.get(url, params=params, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [WARN] Could not fetch tmdb_id={tmdb_id}: {e}")
        return None


def extract_row(data: dict) -> dict:
    """Extract only the fields we need from a TMDB film detail response."""
    release_date = data.get("release_date") or ""
    release_year = int(release_date[:4]) if len(release_date) >= 4 else None

    credits  = data.get("credits") or {}
    crew_raw = credits.get("crew") or []
    cast_raw = credits.get("cast") or []

    # Director (first match)
    director_entry   = next((p for p in crew_raw if p.get("job") == "Director"), None)
    director         = director_entry["name"] if director_entry else None
    director_tmdb_id = director_entry["id"]   if director_entry else None

    # Top 15 cast
    cast_top15 = [
        {
            "name":          p.get("name"),
            "tmdb_person_id": p.get("id"),
            "character":     p.get("character"),
        }
        for p in cast_raw[:15]
    ]

    # Key crew (excluding Director, already stored separately)
    crew_key = [
        {
            "name":          p.get("name"),
            "tmdb_person_id": p.get("id"),
            "job":           p.get("job"),
        }
        for p in crew_raw
        if p.get("job") in KEY_CREW_JOBS
    ]

    # Genres and keywords
    genres   = [{"id": g["id"], "name": g["name"]} for g in (data.get("genres") or [])]
    kw_block = data.get("keywords") or {}
    keywords = [{"id": k["id"], "name": k["name"]} for k in (kw_block.get("keywords") or [])]

    return {
        "tmdb_id":          data["id"],
        "title":            data.get("title") or "",
        "original_title":   data.get("original_title"),
        "release_year":     release_year,
        "poster_path":      data.get("poster_path"),
        "backdrop_path":    data.get("backdrop_path"),
        "overview":         data.get("overview"),
        "genres":           genres,
        "keywords":         keywords,
        "vote_average":     data.get("vote_average"),
        "vote_count":       data.get("vote_count"),
        "runtime":          data.get("runtime"),
        "director":         director,
        "director_tmdb_id": director_tmdb_id,
        "cast_top15":       cast_top15,
        "crew_key":         crew_key,
        "budget":           data.get("budget") or 0,
        "revenue":          data.get("revenue") or 0,
    }


def insert_film(row: dict) -> bool:
    """Insert one film row. Returns True on success, False on error."""
    try:
        supabase_admin.table("films").insert(row).execute()
        return True
    except Exception as e:
        print(f"  [WARN] Insert failed for tmdb_id={row.get('tmdb_id')}: {e}")
        return False


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Import classic films from TMDB into Supabase.")
    parser.add_argument(
        "--limit", type=int, default=None,
        help="Stop after importing this many films (for testing). Omit for full import."
    )
    args = parser.parse_args()

    if not TMDB_API_KEY:
        print("ERROR: TMDB_API_KEY is missing from .env")
        sys.exit(1)

    limit = args.limit
    if limit:
        print(f"--- TEST MODE: importing at most {limit} films ---")
    else:
        print("--- FULL IMPORT: importing all matching films ---")

    print(f"Settings: CLASSIC_BEFORE_YEAR={CLASSIC_BEFORE_YEAR}, MIN_VOTE_COUNT={MIN_VOTE_COUNT}")
    print("Loading existing tmdb_ids from database (for resume / no duplicates)...")

    existing_ids = get_existing_tmdb_ids()
    print(f"Already in database: {len(existing_ids)} films")

    # ── discover: collect all film ids ───────────────────────────────────────
    print("Fetching film list from TMDB discover endpoint...")
    page        = 1
    total_pages = 1
    all_ids     = []

    while page <= total_pages:
        try:
            disc = discover_page(page)
        except Exception as e:
            print(f"  [WARN] discover page {page} failed: {e}. Stopping page fetch.")
            break

        total_pages = disc.get("total_pages", 1)
        results     = disc.get("results", [])
        ids_on_page = [r["id"] for r in results if r.get("id")]
        all_ids.extend(ids_on_page)

        if page == 1:
            total_results = disc.get("total_results", "?")
            print(f"TMDB reports {total_results} matching films across {total_pages} pages.")

        # Stop collecting ids early if we already have enough for --limit
        if limit and len(all_ids) >= limit + len(existing_ids):
            break

        page += 1
        time.sleep(0.1)  # small pause between discover pages

    # Deduplicate and remove already-imported ids
    new_ids = [fid for fid in all_ids if fid not in existing_ids]
    # Preserve order (most-voted first from discover sort)
    seen = set()
    unique_new_ids = []
    for fid in new_ids:
        if fid not in seen:
            seen.add(fid)
            unique_new_ids.append(fid)

    if limit:
        unique_new_ids = unique_new_ids[:limit]

    print(f"Films to import this run: {len(unique_new_ids)}")

    if not unique_new_ids:
        print("Nothing to import — all films already in database.")
    else:
        imported   = 0
        errors     = 0

        for i, tmdb_id in enumerate(unique_new_ids, start=1):
            detail = fetch_film_detail(tmdb_id)
            time.sleep(SLEEP_S)

            if detail is None:
                errors += 1
                continue

            row = extract_row(detail)
            ok  = insert_film(row)
            if ok:
                imported += 1
            else:
                errors += 1

            if i % PROGRESS_EVERY == 0:
                print(f"  Progress: {i} / {len(unique_new_ids)} processed, {imported} imported, {errors} errors")

        print(f"\nThis run: {imported} imported, {errors} errors.")

    # ── final count ───────────────────────────────────────────────────────────
    count_result = supabase_admin.table("films").select("id", count="exact").execute()
    total_in_db  = count_result.count if count_result.count is not None else "?"
    print(f"Import complete. Total films in database: {total_in_db}")


if __name__ == "__main__":
    main()

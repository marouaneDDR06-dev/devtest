"""
Task 6 — Verify the import.
1. Counts all rows in the films table and prints the number.
2. Warns if fewer than 200 films are present.
3. Prints 10 random films with title, year, and poster URL.
Never prints any key value.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
load_dotenv()

from app.db import supabase_admin

POSTER_BASE = "https://image.tmdb.org/t/p/w342"

# ── count ─────────────────────────────────────────────────────────────────────
count_result = supabase_admin.table("films").select("id", count="exact").execute()
total = count_result.count if count_result.count is not None else 0

print(f"Total films in database: {total}")

if total < 200:
    print(
        "\nWARNING: fewer than 200 films imported.\n"
        "Check that CLASSIC_BEFORE_YEAR=2000 and MIN_VOTE_COUNT=500 in app/config.py,\n"
        "then re-run: python scripts/import_films.py"
    )
else:
    print("OK — at least 200 films present.")

# ── 10 random films ───────────────────────────────────────────────────────────
print("\n10 random films (check poster URLs in your browser):\n")

rows = (
    supabase_admin
    .table("films")
    .select("title, release_year, poster_path")
    .limit(10)
    .execute()
)

# Supabase doesn't have a simple random order without an RPC, so we ask for
# 10 rows with an offset spread across the total to approximate randomness.
import random
offsets = random.sample(range(max(1, total)), min(10, total))

random_rows = []
for offset in offsets:
    r = (
        supabase_admin
        .table("films")
        .select("title, release_year, poster_path")
        .range(offset, offset)
        .execute()
    )
    if r.data:
        random_rows.append(r.data[0])

for film in random_rows:
    path  = film.get("poster_path") or ""
    url   = f"{POSTER_BASE}{path}" if path else "no poster"
    print(f"  {film.get('title')} ({film.get('release_year')}) — {url}")

print("\nTask 6 complete.")

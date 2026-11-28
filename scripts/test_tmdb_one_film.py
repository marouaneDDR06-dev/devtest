"""
Task 4 — Fetch ONE film from TMDB to verify the API key and append_to_response.
Film: The Shawshank Redemption (TMDB id 278), released 1994.
Never prints the API key.
"""
import os
import sys
import time
import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("TMDB_API_KEY")
if not API_KEY:
    print("ERROR: TMDB_API_KEY is missing from .env")
    sys.exit(1)

BASE_URL = "https://api.themoviedb.org/3"
FILM_ID  = 278  # The Shawshank Redemption

url = f"{BASE_URL}/movie/{FILM_ID}"
params = {
    "api_key": API_KEY,
    "append_to_response": "credits,keywords",
}

print(f"Fetching TMDB movie id {FILM_ID} ...")

try:
    response = httpx.get(url, params=params, timeout=10)
except httpx.RequestError as e:
    print(f"Network error: {e}")
    sys.exit(1)

if response.status_code == 401:
    print("ERROR: 401 Unauthorized — TMDB_API_KEY in .env is wrong or inactive.")
    sys.exit(1)
if response.status_code == 404:
    print("ERROR: 404 Not Found — TMDB id 278 may have changed. Try id 240 (The Godfather Part II).")
    sys.exit(1)
if response.status_code != 200:
    print(f"ERROR: Unexpected status {response.status_code}")
    sys.exit(1)

data = response.json()

# --- Extract fields ---
title        = data.get("title", "N/A")
release_date = data.get("release_date", "")
year         = release_date[:4] if release_date else "N/A"

# Director from crew
credits  = data.get("credits", {})
crew     = credits.get("crew", [])
cast     = credits.get("cast", [])
director = next((p["name"] for p in crew if p.get("job") == "Director"), "not found")

# Keywords
kw_block = data.get("keywords", {})
keywords = kw_block.get("keywords", [])

print(f"\nTitle            : {title}")
print(f"Year             : {year}")
print(f"Director         : {director}")
print(f"Cast members returned  : {len(cast)}")
print(f"Keywords returned      : {len(keywords)}")
print(f"append_to_response     : credits={'credits' in data}, keywords={'keywords' in data}")
print("\nTask 4 OK — TMDB API key works and append_to_response is functional.")

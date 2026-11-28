"""
Task 0 — Check that all required environment variables are present.
Prints only "found" or "missing" for each key. Never prints key values.
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

KEYS = [
    "TMDB_API_KEY",
    "TMDB_READ_ACCESS_TOKEN",
    "SUPABASE_URL",
    "SUPABASE_ANON_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
]

all_found = True
max_len = max(len(k) for k in KEYS)

for key in KEYS:
    value = os.getenv(key)
    status = "found" if value else "missing"
    if not value:
        all_found = False
    print(f"{key.ljust(max_len + 2)} {status}")

if not all_found:
    print("\nSome keys are missing. Add them to .env before continuing.")
    sys.exit(1)
else:
    print("\nAll keys found. Ready to continue.")

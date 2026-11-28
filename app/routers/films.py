"""
Tasks 8-11 — Film routes.
  GET /                          Home page (hero + row stubs)
  GET /api/row/{slug}            JSON: 20 films for one row (loaded by JS)
  GET /film/{tmdb_id}            Film detail page
  GET /search                    Search + filter page
  GET /category/{slug}           See-all page for a category
"""
import math
import os
from typing import Optional

import json as _json
import jinja2 as _jinja2
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from app.db import supabase_public

router = APIRouter()

BASE_DIR = os.path.dirname(os.path.dirname(__file__))

# cache_size=0 avoids a Jinja2 3.1.6 / Starlette 1.10 LRU-cache bug
# where a dict passed as globals becomes an unhashable cache key.
_jinja_env = _jinja2.Environment(
    loader=_jinja2.FileSystemLoader(os.path.join(BASE_DIR, "templates")),
    autoescape=True,
    cache_size=0,
)

def _format_number(value):
    try:
        return f"{int(value):,}"
    except Exception:
        return value

_jinja_env.filters["format_number"] = _format_number

templates = Jinja2Templates(env=_jinja_env)

PER_PAGE = 20

# ── Row definitions ───────────────────────────────────────────────────────────

GENRE_ROWS = [
    "Horror", "Science Fiction", "Drama", "Comedy",
    "Thriller", "Romance", "Animation", "Adventure", "Crime",
]

DECADE_ROWS = [
    ("1990s",           1990, 1999),
    ("1980s",           1980, 1989),
    ("1970s",           1970, 1979),
    ("1960s and older", 1900, 1969),
]

ALL_ROWS = (
    [("top-rated",  "Top rated classics"),
     ("most-voted", "Most voted")]
  + [(f"genre-{g.lower().replace(' ', '-')}", g) for g in GENRE_ROWS]
  + [(f"decade-{lbl.lower().replace(' ', '-').replace('and-older', '+')}", lbl)
     for lbl, _, _ in DECADE_ROWS]
)

KNOWN_GENRES = GENRE_ROWS + [
    "Action", "Fantasy", "History", "Music", "Mystery", "War", "Western"
]


def _build_query(slug: str):
    """Return (query, label) for a slug, or (None, None) if unknown."""
    base = supabase_public.table("films").select(
        "tmdb_id, title, release_year, poster_path, vote_average"
    )

    if slug == "top-rated":
        return base.order("vote_average", desc=True), "Top rated classics"

    if slug == "most-voted":
        return base.order("vote_count", desc=True), "Most voted"

    if slug.startswith("genre-"):
        genre_slug = slug[len("genre-"):]
        for g in GENRE_ROWS:
            if g.lower().replace(" ", "-") == genre_slug:
                return (
                    base.contains("genres", _json.dumps([{"name": g}]))
                        .order("vote_average", desc=True),
                    g,
                )
        return None, None

    if slug.startswith("decade-"):
        for lbl, y_from, y_to in DECADE_ROWS:
            dec_slug = f"decade-{lbl.lower().replace(' ', '-').replace('and-older', '+')}"
            if slug == dec_slug:
                return (
                    base.gte("release_year", y_from)
                        .lte("release_year", y_to)
                        .order("vote_average", desc=True),
                    lbl,
                )
        return None, None

    return None, None


def _build_counted_query(slug: str):
    """Same as _build_query but selects with count='exact'."""
    base = supabase_public.table("films").select(
        "tmdb_id, title, release_year, poster_path, vote_average",
        count="exact",
    )

    if slug == "top-rated":
        return base.order("vote_average", desc=True), "Top rated classics"

    if slug == "most-voted":
        return base.order("vote_count", desc=True), "Most voted"

    if slug.startswith("genre-"):
        genre_slug = slug[len("genre-"):]
        for g in GENRE_ROWS:
            if g.lower().replace(" ", "-") == genre_slug:
                return (
                    base.contains("genres", _json.dumps([{"name": g}]))
                        .order("vote_average", desc=True),
                    g,
                )
        return None, None

    if slug.startswith("decade-"):
        for lbl, y_from, y_to in DECADE_ROWS:
            dec_slug = f"decade-{lbl.lower().replace(' ', '-').replace('and-older', '+')}"
            if slug == dec_slug:
                return (
                    base.gte("release_year", y_from)
                        .lte("release_year", y_to)
                        .order("vote_average", desc=True),
                    lbl,
                )
        return None, None

    return None, None


# ── Home page ─────────────────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    feat = (
        supabase_public.table("films")
        .select("tmdb_id, title, release_year, overview, poster_path, backdrop_path")
        .not_.is_("backdrop_path", "null")
        .order("vote_average", desc=True)
        .limit(1)
        .execute()
    )
    featured = feat.data[0] if feat.data else None

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "featured":  featured,
            "rows":      [{"slug": s, "label": l} for s, l in ALL_ROWS],
            "row_slugs": [s for s, _ in ALL_ROWS],
        },
    )


# ── Row JSON API ──────────────────────────────────────────────────────────────

@router.get("/api/row/{slug}")
async def row_api(slug: str):
    query, label = _build_query(slug)
    if query is None:
        return JSONResponse({"films": [], "label": slug})
    result = query.limit(PER_PAGE).execute()
    return JSONResponse({"films": result.data or [], "label": label})


# ── Film detail ───────────────────────────────────────────────────────────────

@router.get("/film/{tmdb_id}", response_class=HTMLResponse)
async def film_detail(request: Request, tmdb_id: int):
    result = (
        supabase_public.table("films")
        .select("*")
        .eq("tmdb_id", tmdb_id)
        .limit(1)
        .execute()
    )
    if not result.data:
        return HTMLResponse(
            "<h2 style='color:white;padding:4rem'>Film not found.</h2>",
            status_code=404,
        )
    return templates.TemplateResponse(
        request,
        "film_detail.html",
        {"film": result.data[0]},
    )


# ── Search ────────────────────────────────────────────────────────────────────

@router.get("/search", response_class=HTMLResponse)
async def search(
    request:   Request,
    q:         Optional[str] = Query(default=""),
    genre:     Optional[str] = Query(default=""),
    year_from: Optional[int] = Query(default=None),
    year_to:   Optional[int] = Query(default=None),
    page:      int           = Query(default=1, ge=1),
):
    base = supabase_public.table("films").select(
        "tmdb_id, title, release_year, poster_path, vote_average",
        count="exact",
    )
    if q:
        base = base.ilike("title", f"%{q}%")
    if genre:
        base = base.contains("genres", _json.dumps([{"name": genre}]))
    if year_from:
        base = base.gte("release_year", year_from)
    if year_to:
        base = base.lte("release_year", year_to)

    base   = base.order("vote_average", desc=True)
    offset = (page - 1) * PER_PAGE
    result = base.range(offset, offset + PER_PAGE - 1).execute()

    total       = result.count or 0
    total_pages = max(1, math.ceil(total / PER_PAGE))

    return templates.TemplateResponse(
        request,
        "search.html",
        {
            "films":          result.data or [],
            "query":          q,
            "selected_genre": genre,
            "year_from":      year_from,
            "year_to":        year_to,
            "page":           page,
            "per_page":       PER_PAGE,
            "total":          total,
            "total_pages":    total_pages,
            "genres":         sorted(KNOWN_GENRES),
            "search_query":   q,
        },
    )


# ── Category (see all) ────────────────────────────────────────────────────────

@router.get("/category/{slug}", response_class=HTMLResponse)
async def category(
    request: Request,
    slug:    str,
    page:    int = Query(default=1, ge=1),
):
    query, label = _build_counted_query(slug)
    if query is None:
        return HTMLResponse(
            "<h2 style='color:white;padding:4rem'>Category not found.</h2>",
            status_code=404,
        )

    offset = (page - 1) * PER_PAGE
    result = query.range(offset, offset + PER_PAGE - 1).execute()

    total       = result.count or 0
    total_pages = max(1, math.ceil(total / PER_PAGE))

    return templates.TemplateResponse(
        request,
        "category.html",
        {
            "slug":        slug,
            "label":       label,
            "films":       result.data or [],
            "page":        page,
            "per_page":    PER_PAGE,
            "total":       total,
            "total_pages": total_pages,
        },
    )

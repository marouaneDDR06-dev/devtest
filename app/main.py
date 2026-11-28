"""
Task 7 — FastAPI application entry point.
Run with: uvicorn app.main:app --reload
"""
import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv

load_dotenv()

from app.routers import films as films_router

app = FastAPI(title="Resurrect")

# Static files (CSS, JS, images)
BASE_DIR = os.path.dirname(__file__)
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

# Register routers
app.include_router(films_router.router)

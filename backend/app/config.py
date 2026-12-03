import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Pusta wartość (np. GEMINI_API_KEY="" skopiowane z .env.example) oznacza brak klucza.
GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY") or None
# Pusta lub brakująca wartość oznacza model domyślny.
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Katalog z plikiem bazy; domyślnie katalog backend/.
DATA_DIR: Path = Path(os.getenv("DATA_DIR") or BACKEND_DIR)
DATABASE_URL: str = os.getenv("DATABASE_URL") or (
    f"sqlite:///{(DATA_DIR / 'week_planner.db').as_posix()}"
)

# Port backendu; pusta wartość oznacza domyślny.
BACKEND_PORT: int = int(os.getenv("BACKEND_PORT") or 8000)

# Zbudowany frontend serwowany pod `/`. W programie spakowanym PyInstallerem
# leży w katalogu paczki (`frontend_dist`), inaczej w repozytorium.
if getattr(sys, "frozen", False):
    _DEFAULT_FRONTEND_DIST = Path(sys._MEIPASS) / "frontend_dist"
else:
    _DEFAULT_FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"
FRONTEND_DIST: Path = Path(os.getenv("FRONTEND_DIST") or _DEFAULT_FRONTEND_DIST)

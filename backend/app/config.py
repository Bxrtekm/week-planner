import os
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

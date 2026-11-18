import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Pusta wartość (np. OPENAI_API_KEY="" skopiowane z .env.example) oznacza brak klucza.
OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY") or None

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Katalog z plikiem bazy; domyślnie katalog backend/.
DATA_DIR: Path = Path(os.getenv("DATA_DIR") or BACKEND_DIR)
DATABASE_URL: str = os.getenv("DATABASE_URL") or (
    f"sqlite:///{(DATA_DIR / 'week_planner.db').as_posix()}"
)

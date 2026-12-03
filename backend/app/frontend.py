"""Serwowanie zbudowanego frontendu (`frontend/dist`) przez backend.

W trybie produkcyjnym Electron otwiera `http://127.0.0.1:<port>/`, więc backend
podaje stronę i jej pliki; podczas pracy deweloperskiej robi to Vite.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

_ALL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]


def mount_frontend(app: FastAPI, dist: Path) -> bool:
    """Montuje `dist` pod `/`, jeśli zawiera `index.html`. Wołać po routerach API."""
    if not (dist / "index.html").is_file():
        return False

    # Bez tego nieznany adres /api/... trafiłby do plików statycznych i dostał
    # tekstowe 404 zamiast JSON-a, którego oczekuje frontend.
    @app.api_route("/api/{path:path}", methods=_ALL_METHODS, include_in_schema=False)
    def unknown_api(path: str):
        raise HTTPException(status_code=404, detail="Nie znaleziono")

    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return True

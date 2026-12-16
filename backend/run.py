"""Punkt startowy backendu spakowanego PyInstallerem (`week-planner-backend`).

Obiekt aplikacji jest importowany wprost (nie jako napis „app.main:app”), żeby
PyInstaller wykrył i dołączył cały pakiet.
"""

import sys

import uvicorn

from app import config
from app.main import app

if __name__ == "__main__":
    # Electron czyta stderr jako UTF-8, a Windows domyślnie używa np. cp1250.
    sys.stderr.reconfigure(encoding="utf-8")
    uvicorn.run(app, host="127.0.0.1", port=config.BACKEND_PORT)

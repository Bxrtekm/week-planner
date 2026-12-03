"""Punkt startowy backendu spakowanego PyInstallerem (`week-planner-backend`).

Obiekt aplikacji jest importowany wprost (nie jako napis „app.main:app”), żeby
PyInstaller wykrył i dołączył cały pakiet.
"""

import uvicorn

from app import config
from app.main import app

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=config.BACKEND_PORT)

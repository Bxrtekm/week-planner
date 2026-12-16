# -*- mode: python ; coding: utf-8 -*-
# Pakowanie backendu: `npm run package:backend` (katalog główny repozytorium).
# Tryb katalogu (onedir): brak rozpakowywania przy każdym starcie programu.
import os

from PyInstaller.utils.hooks import collect_submodules

datas = [
    ("alembic", "alembic"),
    ("alembic.ini", "."),
    ("../frontend/dist", "frontend_dist"),
]
# Klucz Gemini jest wbudowywany w paczkę: `.env` (tylko klucz i model, przygotowany
# przez scripts/package-backend.js) trafia obok pakietu `app`, gdzie szuka go
# `config.py`. Każdy z paczką może go odczytać — nie publikować instalatora.
package_env = os.path.join(SPECPATH, "build", "package-env", ".env")
if os.path.isfile(package_env):
    datas.append((package_env, "."))

a = Analysis(
    ["run.py"],
    datas=datas,
    # Alembic `env.py` importuje modele dynamicznie, więc dołączamy cały pakiet.
    hiddenimports=collect_submodules("app"),
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="week-planner-backend",
    console=True,
)
coll = COLLECT(exe, a.binaries, a.datas, name="week-planner-backend")

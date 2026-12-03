# -*- mode: python ; coding: utf-8 -*-
# Pakowanie backendu: `npm run package:backend` (katalog główny repozytorium).
# Tryb katalogu (onedir): brak rozpakowywania przy każdym starcie programu.
from PyInstaller.utils.hooks import collect_submodules

a = Analysis(
    ["run.py"],
    datas=[
        ("alembic", "alembic"),
        ("alembic.ini", "."),
        ("../frontend/dist", "frontend_dist"),
    ],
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

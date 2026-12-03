from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import config, database
from app.frontend import mount_frontend
from app.routers import (
    assistant,
    chat,
    events,
    health,
    planning,
    preferences,
    proposals,
    semester,
    tasks,
    timetable_import,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if database.SessionLocal is None:
        database.init_db(config.DATABASE_URL)
    yield


app = FastAPI(title="Week Planner", lifespan=lifespan)

app.include_router(health.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(semester.router, prefix="/api")
app.include_router(proposals.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(timetable_import.router, prefix="/api")
app.include_router(preferences.router, prefix="/api")
app.include_router(planning.router, prefix="/api")
app.include_router(assistant.router, prefix="/api")

# Musi być po routerach API: montaż pod `/` łapie wszystkie pozostałe adresy.
mount_frontend(app, config.FRONTEND_DIST)

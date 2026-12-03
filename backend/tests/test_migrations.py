from sqlalchemy import create_engine, inspect, text

from app import database


def test_migrations_create_all_tables(db_url, monkeypatch):
    # init_db ustawia SessionLocal; monkeypatch przywróci poprzednią wartość.
    monkeypatch.setattr(database, "SessionLocal", None)
    database.init_db(db_url)
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert tables == {
        "alembic_version",
        "tasks",
        "events",
        "semesters",
        "semester_weeks",
        "calendar_exceptions",
        "class_series",
        "conversations",
        "chat_messages",
        "proposals",
        "preferences",
    }


def test_foreign_keys_enabled(db):
    assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1

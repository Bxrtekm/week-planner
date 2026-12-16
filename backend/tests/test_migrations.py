from alembic import command
from alembic.config import Config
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


def test_theme_migration_keeps_saved_preferences(db_url, monkeypatch):
    monkeypatch.setattr(database, "SessionLocal", None)
    config = Config(str(database.ALEMBIC_INI))
    config.set_main_option(
        "script_location", str(database.ALEMBIC_INI.parent / "alembic")
    )
    config.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    command.upgrade(config, "0003")
    engine = create_engine(db_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO preferences VALUES (1, '07:00:00.000000', "
                "'21:00:00.000000', '09:00:00.000000', '15:00:00.000000', 25)"
            )
        )
    database.init_db(db_url)
    query = text("SELECT theme, break_minutes, weekday_start FROM preferences")
    with engine.connect() as connection:
        assert connection.execute(query).one() == ("system", 25, "07:00:00.000000")
    command.downgrade(config, "0003")
    with engine.connect() as connection:
        kept = connection.execute(text("SELECT * FROM preferences")).one()
    engine.dispose()
    assert len(kept) == 6 and kept.break_minutes == 25


def test_foreign_keys_enabled(db):
    assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1

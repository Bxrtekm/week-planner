import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app


@pytest.fixture
def db_url(tmp_path):
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def client(db_url):
    database.init_db(db_url)
    with TestClient(app) as test_client:
        yield test_client
    database.SessionLocal = None


@pytest.fixture
def db(client):
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.close()

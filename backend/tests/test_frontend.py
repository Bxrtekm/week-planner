import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.frontend import mount_frontend
from app.routers import health


@pytest.fixture
def dist(tmp_path):
    (tmp_path / "index.html").write_text("<p>Week Planner</p>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    return tmp_path


def make_client(directory):
    app = FastAPI()
    app.include_router(health.router, prefix="/api")
    mounted = mount_frontend(app, directory)
    return mounted, TestClient(app)


def test_index_served_at_root(dist):
    mounted, client = make_client(dist)
    assert mounted is True
    response = client.get("/")
    assert response.status_code == 200
    assert "Week Planner" in response.text


def test_asset_served(dist):
    _, client = make_client(dist)
    assert client.get("/assets/app.js").status_code == 200


def test_api_still_works(dist):
    _, client = make_client(dist)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["app"] == "week-planner"


def test_unknown_api_path_is_json_404(dist):
    _, client = make_client(dist)
    for method in ("get", "post"):
        response = getattr(client, method)("/api/nie-ma")
        assert response.status_code == 404
        assert "detail" in response.json()


def test_missing_dist_is_not_mounted(tmp_path):
    mounted, client = make_client(tmp_path)
    assert mounted is False
    assert client.get("/").status_code == 404
    assert client.get("/api/health").status_code == 200

import importlib

import pytest

from app import config


@pytest.fixture
def reload_config(monkeypatch):
    yield lambda: importlib.reload(config)
    # Przywracamy środowisko i moduł, żeby wartości z testu nie przeciekały dalej.
    monkeypatch.undo()
    importlib.reload(config)


def test_gemini_api_key_is_read_from_environment(monkeypatch, reload_config):
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    reload_config()
    assert config.GEMINI_API_KEY == "g-test"


def test_empty_gemini_api_key_is_treated_as_missing(monkeypatch, reload_config):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    reload_config()
    assert config.GEMINI_API_KEY is None


def test_gemini_model_defaults_to_flash_lite(monkeypatch, reload_config):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    reload_config()
    assert config.GEMINI_MODEL == "gemini-3.5-flash-lite"


def test_gemini_model_can_be_overridden(monkeypatch, reload_config):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.6-flash")
    reload_config()
    assert config.GEMINI_MODEL == "gemini-3.6-flash"


def test_frontend_dist_can_be_overridden(monkeypatch, reload_config, tmp_path):
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path))
    reload_config()
    assert config.FRONTEND_DIST == tmp_path


def test_frontend_dist_defaults_to_repo_build(monkeypatch, reload_config):
    monkeypatch.delenv("FRONTEND_DIST", raising=False)
    reload_config()
    assert config.FRONTEND_DIST == config.BACKEND_DIR.parent / "frontend" / "dist"


def test_backend_port_from_environment(monkeypatch, reload_config):
    monkeypatch.setenv("BACKEND_PORT", "8765")
    reload_config()
    assert config.BACKEND_PORT == 8765
    monkeypatch.setenv("BACKEND_PORT", "")
    reload_config()
    assert config.BACKEND_PORT == 8000

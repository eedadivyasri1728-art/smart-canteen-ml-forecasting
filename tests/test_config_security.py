import pytest

from app import create_app
from conftest import TestConfig


def test_production_refuses_default_secret_key(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    class Config(TestConfig):
        SECRET_KEY = "local-development-key-change-before-deployment"
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(Config)


def test_production_refuses_default_admin_password(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    class Config(TestConfig):
        ADMIN_PASSWORD = "ChangeMe123!"
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        create_app(Config)


def test_production_starts_with_custom_secrets(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    assert create_app(TestConfig) is not None

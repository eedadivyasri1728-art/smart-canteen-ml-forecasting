from datetime import time, timedelta

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import DailyMenu, Meal, TimeSlot, User
from app.services.clock import local_now


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "connect_args": {"check_same_thread": False},
        "poolclass": __import__("sqlalchemy.pool", fromlist=["StaticPool"]).StaticPool,
    }
    SECRET_KEY = "test-secret"
    ADMIN_PASSWORD = "test-admin-password"


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.session.add_all([
            Meal(name="Veg Biryani", category="lunch", price=3.5, is_veg=True, description="Rice"),
            Meal(name="Samosa", category="snack", price=0.75, is_veg=True),
            Meal(name="Chicken Bowl", category="lunch", price=4.25, is_veg=False),
        ])
        db.session.add_all([
            TimeSlot(start_time=time(12, 0), end_time=time(12, 15), capacity=2),
            TimeSlot(start_time=time(12, 15), end_time=time(12, 30), capacity=1),
        ])
        admin = User(name="Admin", email="admin@test.local", role="admin")
        admin.set_password("AdminPass123")
        db.session.add(admin)
        db.session.commit()
        tomorrow = local_now().date() + timedelta(days=1)
        for meal_id, portions in ((1, 10), (2, 3)):
            db.session.add(DailyMenu(menu_date=tomorrow, meal_id=meal_id, portions_total=portions, portions_remaining=portions))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def tomorrow(app):
    with app.app_context():
        return (local_now().date() + timedelta(days=1)).isoformat()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, email="student@test.local", name="Student"):
    return client.post("/api/v1/auth/register", json={"name": name, "email": email, "password": "Password123"})


@pytest.fixture()
def student(client):
    assert register(client).status_code == 201
    return client


@pytest.fixture()
def admin(app):
    client = app.test_client()
    response = client.post("/api/v1/auth/login", json={"email": "admin@test.local", "password": "AdminPass123"})
    assert response.status_code == 200
    return client


def book(client, date, slot_id=1, items=None):
    return client.post("/api/v1/reservations", json={"date": date, "slot_id": slot_id, "items": items or [{"meal_id": 1, "quantity": 1}]})

from app.extensions import db
from app.models import DailyMenu
from conftest import book, register


def test_booking_succeeds_and_reduces_portions(app, student, tomorrow):
    response = book(student, tomorrow, items=[{"meal_id": 1, "quantity": 2}])
    assert response.status_code == 201
    data = response.get_json()["data"]
    assert len(data["pickup_code"]) == 6 and data["total"] == 7.0
    with app.app_context():
        assert DailyMenu.query.filter_by(meal_id=1).one().portions_remaining == 8


def test_duplicate_booking_in_same_slot_is_rejected(student, tomorrow):
    assert book(student, tomorrow).status_code == 201
    response = book(student, tomorrow)
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "DUPLICATE_RESERVATION"


def test_out_of_stock_is_rejected(student, tomorrow):
    response = book(student, tomorrow, items=[{"meal_id": 2, "quantity": 5}, ])
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "OUT_OF_STOCK"


def test_full_slot_is_rejected(app, student, tomorrow):
    assert book(student, tomorrow, slot_id=2).status_code == 201
    other = app.test_client()
    register(other, email="second@test.local", name="Second")
    response = book(other, tomorrow, slot_id=2)
    assert response.get_json()["error"]["code"] == "SLOT_FULL"


def test_past_date_is_rejected(student):
    response = book(student, "2020-01-01")
    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "INVALID_DATE"


def test_more_than_five_dishes_is_rejected(student, tomorrow):
    items = [{"meal_id": i, "quantity": 1} for i in range(1, 7)]
    assert book(student, tomorrow, items=items).status_code == 400


def test_cancel_restores_portions(app, student, tomorrow):
    reservation = book(student, tomorrow, items=[{"meal_id": 1, "quantity": 3}]).get_json()["data"]
    response = student.post(f"/api/v1/reservations/{reservation['id']}/cancel")
    assert response.status_code == 200 and response.get_json()["data"]["status"] == "cancelled"
    with app.app_context():
        assert DailyMenu.query.filter_by(meal_id=1).one().portions_remaining == 10


def test_cannot_cancel_another_students_order(app, student, tomorrow):
    reservation = book(student, tomorrow).get_json()["data"]
    other = app.test_client()
    register(other, email="second@test.local", name="Second")
    assert other.post(f"/api/v1/reservations/{reservation['id']}/cancel").status_code == 404

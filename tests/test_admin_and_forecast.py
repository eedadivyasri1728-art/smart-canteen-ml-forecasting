from app.services.ml_service import predict_demand


def test_students_cannot_open_admin_routes(student):
    assert student.get("/api/v1/admin/overview").status_code == 403
    assert student.get("/api/v1/admin/forecast").status_code == 403


def test_admin_overview_counts_reservations(admin):
    data = admin.get("/api/v1/admin/overview").get_json()["data"]
    assert data["meal_count"] == 3 and len(data["slots"]) == 2


def test_forecast_uses_fallback_without_model(app, admin, tomorrow):
    items = admin.get(f"/api/v1/admin/forecast?date={tomorrow}").get_json()["data"]["items"]
    assert items and all(row["mode"] == "fallback" for row in items)
    assert all(row["suggested_portions"] >= row["predicted_qty"] for row in items)


def test_predict_demand_orders_by_quantity(app):
    from datetime import date
    with app.app_context():
        rows = predict_demand(date.today())
    quantities = [row["predicted_qty"] for row in rows]
    assert quantities == sorted(quantities, reverse=True)


def test_admin_can_update_menu(admin, tomorrow):
    response = admin.put("/api/v1/admin/menu", json={"date": tomorrow, "items": [{"meal_id": 3, "portions": 12}]})
    assert response.status_code == 200
    items = admin.get(f"/api/v1/menu?date={tomorrow}").get_json()["data"]["items"]
    assert any(item["meal_id"] == 3 and item["portions_remaining"] == 12 for item in items)

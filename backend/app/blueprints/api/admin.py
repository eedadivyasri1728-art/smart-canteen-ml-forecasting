"""Admin management API: meals, daily menu, pickup windows and pickups."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import case, update
from sqlalchemy.exc import IntegrityError

from app.blueprints.api import bp
from app.blueprints.api.routes import BadRequest, error, json_body, parse_date, reservation_data, text_field
from app.extensions import db
from app.models import DailyMenu, Meal, Reservation, TimeSlot
from app.services.ml_service import predict_demand
from app.services.clock import local_now

CATEGORIES = ("breakfast", "lunch", "snack", "beverage", "dessert")


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if current_user.role != "admin":
            return error("FORBIDDEN", "Admin access required.", 403)
        return view(*args, **kwargs)

    return wrapper


def whole_number(value, label, low, high):
    if isinstance(value, bool) or not str(value).strip().isdigit() or not low <= int(value) <= high:
        raise BadRequest(f"{label} must be a whole number from {low} to {high}.")
    return int(value)


def save(conflict_message):
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error("CONFLICT", conflict_message, 409)
    return None


def meal_data(meal):
    return {"id": meal.id, "name": meal.name, "category": meal.category, "price": float(meal.price), "is_veg": meal.is_veg, "description": meal.description or "", "is_active": meal.is_active}


def apply_meal(meal, payload):
    name = text_field(payload, "name").strip()
    description = text_field(payload, "description").strip()
    try:
        price = Decimal(str(payload.get("price")))
    except InvalidOperation:
        raise BadRequest("Enter a price.") from None
    if not 2 <= len(name) <= 100 or len(description) > 255:
        raise BadRequest("Use a name of 2-100 characters and a description under 255.")
    if not price.is_finite() or not 0 <= price <= 10000:
        raise BadRequest("Price must be between 0 and 10000.")
    if payload.get("category") not in CATEGORIES:
        raise BadRequest("Choose a category.")
    meal.name, meal.description, meal.price = name, description, price
    meal.category, meal.is_veg = payload["category"], bool(payload.get("is_veg"))
    meal.is_active = bool(payload.get("is_active", True))


@bp.get("/admin/meals")
@admin_required
def admin_meals():
    return jsonify(data=[meal_data(meal) for meal in Meal.query.order_by(Meal.category, Meal.name).all()])


@bp.post("/admin/meals")
@bp.put("/admin/meals/<int:meal_id>")
@admin_required
def save_meal(meal_id=None):
    meal = db.session.get(Meal, meal_id) if meal_id else Meal()
    if meal is None:
        return error("NOT_FOUND", "Meal not found.", 404)
    apply_meal(meal, json_body())
    db.session.add(meal)
    return save("A meal with that name already exists.") or (jsonify(data=meal_data(meal)), 200 if meal_id else 201)


@bp.get("/admin/menu")
@admin_required
def admin_menu():
    target = parse_date(request.args.get("date"))
    entries = {entry.meal_id: entry for entry in DailyMenu.query.filter_by(menu_date=target).all()}
    suggested = {row["meal_id"]: row["suggested_portions"] for row in predict_demand(target)}
    items = []
    for meal in Meal.query.filter_by(is_active=True).order_by(Meal.category, Meal.name).all():
        entry = entries.get(meal.id)
        items.append({"meal_id": meal.id, "name": meal.name, "category": meal.category, "portions": entry.portions_total if entry else 0, "sold": entry.portions_total - entry.portions_remaining if entry else 0, "suggested": suggested.get(meal.id, 0)})
    return jsonify(data={"date": target.isoformat(), "items": items})


@bp.put("/admin/menu")
@admin_required
def save_menu():
    payload = json_body()
    target = parse_date(payload.get("date") or "")
    if target < local_now().date():
        raise BadRequest("Past menus cannot be changed.")
    if not isinstance(payload.get("items"), list):
        raise BadRequest("Send the menu items.")
    for item in payload["items"]:
        if not isinstance(item, dict):
            raise BadRequest("Each menu item must be an object.")
        meal = db.session.get(Meal, whole_number(item.get("meal_id"), "Meal", 1, 10**9))
        if meal is None or not meal.is_active:
            raise BadRequest("That meal is not available.")
        portions = whole_number(item.get("portions"), "Portions", 0, 10000)
        match = (DailyMenu.menu_date == target, DailyMenu.meal_id == meal.id)
        entry = DailyMenu.query.filter(*match).first()
        if entry is None:
            if portions:
                db.session.add(DailyMenu(menu_date=target, meal_id=meal.id, portions_total=portions, portions_remaining=portions))
            continue
        # Computed in SQL so a booking made at the same moment is not overwritten.
        sold = DailyMenu.portions_total - DailyMenu.portions_remaining
        total = case((sold > portions, sold), else_=portions)
        db.session.execute(update(DailyMenu).where(*match).values(portions_total=total, portions_remaining=total - sold))
        if not portions:
            db.session.execute(db.delete(DailyMenu).where(*match, DailyMenu.portions_total == 0))
    return save("The menu changed while saving. Try again.") or jsonify(data={"saved": True})


def slot_data(slot):
    return {"id": slot.id, "start": slot.start_time.strftime("%H:%M"), "end": slot.end_time.strftime("%H:%M"), "capacity": slot.capacity, "is_active": slot.is_active}


@bp.get("/admin/slots")
@admin_required
def admin_slots():
    return jsonify(data=[slot_data(slot) for slot in TimeSlot.query.order_by(TimeSlot.start_time).all()])


@bp.post("/admin/slots")
@admin_required
def add_slot():
    payload = json_body()
    try:
        start = time.fromisoformat(text_field(payload, "start"))
        end = time.fromisoformat(text_field(payload, "end"))
    except ValueError:
        raise BadRequest("Enter a start and end time.") from None
    if end <= start:
        raise BadRequest("The end time must be after the start.")
    slot = TimeSlot(start_time=start, end_time=end, capacity=whole_number(payload.get("capacity"), "Capacity", 1, 1000))
    db.session.add(slot)
    return save("That pickup window already exists.") or (jsonify(data=slot_data(slot)), 201)


@bp.put("/admin/slots/<int:slot_id>")
@admin_required
def edit_slot(slot_id):
    slot = db.session.get(TimeSlot, slot_id)
    if slot is None:
        return error("NOT_FOUND", "Pickup window not found.", 404)
    payload = json_body()
    slot.capacity = whole_number(payload.get("capacity"), "Capacity", 1, 1000)
    slot.is_active = bool(payload.get("is_active"))
    return save("Could not save the pickup window.") or jsonify(data=slot_data(slot))


@bp.get("/admin/reservations")
@admin_required
def admin_reservations():
    target = parse_date(request.args.get("date"))
    rows = Reservation.query.filter_by(reservation_date=target).order_by(Reservation.slot_id, Reservation.id).all()
    return jsonify(data=[{**reservation_data(row), "student": row.user.name} for row in rows])


@bp.post("/admin/reservations/<int:reservation_id>/collect")
@admin_required
def collect(reservation_id):
    result = db.session.execute(update(Reservation).where(Reservation.id == reservation_id, Reservation.status == "confirmed", Reservation.reservation_date <= local_now().date()).values(status="collected", collected_at=datetime.now(timezone.utc)))
    if result.rowcount != 1:
        db.session.rollback()
        return error("CONFLICT", "Only confirmed orders due today or earlier can be marked collected.", 409)
    db.session.commit()
    return jsonify(data={"collected": True})

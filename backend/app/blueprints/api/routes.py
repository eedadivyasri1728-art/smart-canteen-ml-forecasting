from datetime import date

from flask import jsonify, request, session
from flask_login import current_user, login_required

from app.blueprints.api import bp
from app.models import DailyMenu, Reservation
from app.extensions import db
from app.services.reservation_service import BookingError, can_cancel, cancel_reservation, create_reservation
from app.services.slot_service import get_slots
from app.services.clock import local_now


def error(code, message, status):
    return jsonify(error={"code": code, "message": message}), status


class BadRequest(ValueError):
    pass


@bp.errorhandler(BadRequest)
def handle_bad_request(exc):
    return error("VALIDATION_ERROR", str(exc), 400)


@bp.errorhandler(BookingError)
def handle_booking_error(exc):
    return error(exc.code, exc.message, exc.status)


def json_body():
    payload = request.get_json(silent=True)
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise BadRequest("Send a JSON object.")
    return payload


def text_field(payload, key):
    value = payload.get(key) or ""
    if not isinstance(value, str):
        raise BadRequest(f"{key.replace('_', ' ').capitalize()} must be text.")
    return value


def parse_date(value):
    if value is None:
        return local_now().date()
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise BadRequest("Use a valid date (YYYY-MM-DD).") from None


@bp.get("/me")
def me():
    if not current_user.is_authenticated:
        return jsonify(data=None)
    return jsonify(data={"id": current_user.id, "name": current_user.name, "email": current_user.email, "role": current_user.role})


@bp.post("/auth/login")
def api_login():
    from app.models import User
    payload = json_body()
    user = User.query.filter_by(email=text_field(payload, "email").strip().lower(), is_active=True).first()
    if not user or not user.check_password(text_field(payload, "password")):
        return error("UNAUTHENTICATED", "Email or password is incorrect.", 401)
    from flask_login import login_user
    login_user(user)
    return jsonify(data={"id": user.id, "name": user.name, "email": user.email, "role": user.role})


@bp.post("/auth/register")
def api_register():
    import re
    from app.extensions import db
    from app.models import User
    payload = json_body()
    name, email, password = text_field(payload, "name").strip(), text_field(payload, "email").strip().lower(), text_field(payload, "password")
    if not 2 <= len(name) <= 80 or len(email) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return error("VALIDATION_ERROR", "Provide a name, valid email, and password with 8 characters, a letter and a number.", 400)
    if User.query.filter_by(email=email).first():
        return error("VALIDATION_ERROR", "An account with that email already exists.", 409)
    user = User(name=name, email=email, role="student")
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    from flask_login import login_user
    login_user(user)
    return jsonify(data={"id": user.id, "name": user.name, "email": user.email, "role": user.role}), 201


@bp.post("/auth/logout")
@login_required
def api_logout():
    from flask_login import logout_user
    logout_user()
    return jsonify(data={"logged_out": True})


@bp.get("/menu")
@login_required
def menu():
    target = parse_date(request.args.get("date"))
    rows = DailyMenu.query.filter_by(menu_date=target).join(DailyMenu.meal).filter_by(is_active=True).all()
    data = [{"meal_id": row.meal_id, "name": row.meal.name, "category": row.meal.category, "price": float(row.meal.price), "is_veg": row.meal.is_veg, "portions_remaining": row.portions_remaining} for row in rows]
    return jsonify(data={"date": target.isoformat(), "items": data})


@bp.get("/slots")
@login_required
def slots():
    target = parse_date(request.args.get("date"))
    return jsonify(data=get_slots(target))


@bp.get("/recommendations/slots")
@login_required
def recommend_slots():
    target = parse_date(request.args.get("date"))
    suggestions = [slot for slot in get_slots(target) if slot["remaining"] > 0 and not slot["closed"]]
    preferred = request.args.get("around")
    if preferred:
        from datetime import datetime
        try:
            reference = datetime.strptime(preferred, "%H:%M").time()
        except ValueError:
            raise BadRequest("Use a time like 13:00.") from None
        def rank(slot):
            slot_time = datetime.strptime(slot["start"], "%H:%M").time()
            distance = abs((slot_time.hour * 60 + slot_time.minute) - (reference.hour * 60 + reference.minute))
            return slot["load_ratio"] + 0.05 * distance / 15
        suggestions.sort(key=rank)
    else:
        suggestions.sort(key=lambda slot: slot["load_ratio"])
    for slot in suggestions:
        slot["expected_load_ratio"] = slot["load_ratio"]
        slot["reason"] = "A quieter pickup window based on current bookings."
    return jsonify(data=suggestions[:3])


def reservation_data(row):
    return {
        "id": row.id, "date": row.reservation_date.isoformat(), "status": row.status,
        "pickup_code": row.pickup_code, "total": float(row.total),
        "slot": {"start": row.slot.start_time.strftime("%H:%M"), "end": row.slot.end_time.strftime("%H:%M")},
        "items": [{"name": item.meal.name, "quantity": item.quantity} for item in row.items],
        "can_cancel": can_cancel(row),
    }


@bp.post("/reservations")
@login_required
def reserve():
    reservation = create_reservation(current_user, json_body())
    return jsonify(data=reservation_data(reservation)), 201


@bp.get("/reservations")
@login_required
def reservations():
    rows = Reservation.query.filter_by(user_id=current_user.id).order_by(Reservation.reservation_date.desc(), Reservation.id.desc()).all()
    return jsonify(data=[reservation_data(row) for row in rows])


@bp.post("/reservations/<int:reservation_id>/cancel")
@login_required
def cancel(reservation_id):
    reservation = db.session.get(Reservation, reservation_id)
    if reservation is None or reservation.user_id != current_user.id:
        return error("NOT_FOUND", "Order not found.", 404)
    cancel_reservation(reservation)
    return jsonify(data=reservation_data(reservation))


@bp.get("/admin/overview")
@login_required
def admin_overview():
    if current_user.role != "admin":
        return error("FORBIDDEN", "Admin access required.", 403)
    from app.models import Meal
    target = parse_date(request.args.get("date"))
    rows = Reservation.query.filter_by(reservation_date=target, status="confirmed").all()
    return jsonify(data={"date": target.isoformat(), "reservation_count": len(rows), "meal_count": Meal.query.filter_by(is_active=True).count(), "slots": get_slots(target)})


@bp.get("/admin/forecast")
@login_required
def admin_forecast():
    if current_user.role != "admin":
        return error("FORBIDDEN", "Admin access required.", 403)
    from app.services.ml_service import predict_demand
    target = parse_date(request.args.get("date"))
    return jsonify(data={"date": target.isoformat(), "items": predict_demand(target)})


@bp.get("/assistant/menu-insight")
@login_required
def menu_insight():
    from app.services.text_generation_service import generate_menu_insight
    target = parse_date(request.args.get("date"))
    rows = DailyMenu.query.filter_by(menu_date=target).join(DailyMenu.meal).filter_by(is_active=True).all()
    meals = [{"meal_id": row.meal_id, "name": row.meal.name, "category": row.meal.category, "description": row.meal.description or "Prepared by the canteen.", "price": float(row.meal.price), "is_veg": row.meal.is_veg, "portions_remaining": row.portions_remaining} for row in rows]
    return jsonify(data=generate_menu_insight(meals, get_slots(target)))

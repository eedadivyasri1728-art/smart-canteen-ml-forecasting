from datetime import date, datetime, timedelta

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.admin import bp
from app.extensions import db
from app.models import DailyMenu, Meal, Reservation, TimeSlot
from app.services.ml_service import predict_demand
from app.services.slot_service import get_slots


@bp.before_request
@login_required
def require_admin():
    if current_user.role != "admin":
        abort(403)
    return None


@bp.get("")
@bp.get("/")
def dashboard():
    target = date.today()
    reservations = Reservation.query.filter_by(reservation_date=target, status="confirmed").all()
    forecasts = predict_demand(target)
    return render_template("admin/dashboard.html", reservations=reservations, forecasts=forecasts, slots=get_slots(target), target=target)


@bp.route("/meals", methods=["GET", "POST"])
def meals():
    if request.method == "POST":
        meal = Meal(name=request.form["name"].strip(), category=request.form["category"], price=request.form["price"], is_veg=request.form.get("is_veg") == "on", description=request.form.get("description", "").strip())
        db.session.add(meal)
        db.session.commit()
        flash("Meal added to the catalogue.", "success")
        return redirect(url_for("admin.meals"))
    return render_template("admin/meals.html", meals=Meal.query.order_by(Meal.category, Meal.name).all())


@bp.post("/meals/<int:meal_id>/deactivate")
def deactivate_meal(meal_id):
    meal = Meal.query.get_or_404(meal_id)
    meal.is_active = False
    db.session.commit()
    flash(f"{meal.name} is now inactive.", "success")
    return redirect(url_for("admin.meals"))


@bp.route("/menu", methods=["GET", "POST"])
def daily_menu():
    target = date.fromisoformat(request.values.get("date", (date.today() + timedelta(days=1)).isoformat()))
    if request.method == "POST":
        for meal in Meal.query.filter_by(is_active=True).all():
            value = request.form.get(f"portions_{meal.id}", "").strip()
            if value.isdigit() and int(value) > 0:
                entry = DailyMenu.query.filter_by(menu_date=target, meal_id=meal.id).first()
                if entry is None:
                    entry = DailyMenu(menu_date=target, meal_id=meal.id, portions_total=int(value), portions_remaining=int(value))
                    db.session.add(entry)
                else:
                    sold = entry.portions_total - entry.portions_remaining
                    entry.portions_total = max(int(value), sold)
                    entry.portions_remaining = entry.portions_total - sold
        db.session.commit()
        flash("Menu and portion limits saved.", "success")
        return redirect(url_for("admin.daily_menu", date=target.isoformat()))
    existing = {entry.meal_id: entry for entry in DailyMenu.query.filter_by(menu_date=target).all()}
    return render_template("admin/menu.html", target=target, meals=Meal.query.filter_by(is_active=True).order_by(Meal.category, Meal.name).all(), existing=existing, forecasts=predict_demand(target))


@bp.route("/slots", methods=["GET", "POST"])
def slots():
    if request.method == "POST":
        from datetime import time
        slot = TimeSlot(start_time=time.fromisoformat(request.form["start_time"]), end_time=time.fromisoformat(request.form["end_time"]), capacity=int(request.form["capacity"]))
        if slot.end_time <= slot.start_time or slot.capacity < 1:
            flash("Choose an end time after the start and a positive capacity.", "error")
        else:
            db.session.add(slot)
            db.session.commit()
            flash("Pickup time added.", "success")
            return redirect(url_for("admin.slots"))
    return render_template("admin/slots.html", slots=TimeSlot.query.order_by(TimeSlot.start_time).all())


@bp.get("/reservations")
def all_reservations():
    target = date.fromisoformat(request.args.get("date", date.today().isoformat()))
    reservations = Reservation.query.filter_by(reservation_date=target).order_by(Reservation.id.desc()).all()
    return render_template("admin/reservations.html", reservations=reservations, target=target)


@bp.post("/reservations/<int:reservation_id>/collect")
def collect(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    if reservation.status == "confirmed":
        reservation.status = "collected"
        reservation.collected_at = datetime.utcnow()
        db.session.commit()
        flash("Pickup marked as collected.", "success")
    return redirect(url_for("admin.all_reservations", date=reservation.reservation_date.isoformat()))

from datetime import date

from flask import abort, render_template, request
from flask_login import current_user, login_required

from app.blueprints.student import bp
from app.models import DailyMenu, Reservation
from app.services.slot_service import get_slots


@bp.get("/")
def home():
    if current_user.is_authenticated:
        return render_template("student/menu.html", menu_date=date.today(), menu=DailyMenu.query.filter_by(menu_date=date.today()).all(), slots=get_slots(date.today()))
    return render_template("student/landing.html")


@bp.get("/menu")
@login_required
def menu():
    menu_date = date.fromisoformat(request.args.get("date", date.today().isoformat()))
    menu = DailyMenu.query.filter_by(menu_date=menu_date).join(DailyMenu.meal).filter_by(is_active=True).all()
    return render_template("student/menu.html", menu_date=menu_date, menu=menu, slots=get_slots(menu_date))


@bp.get("/reservations")
@login_required
def reservations():
    items = Reservation.query.filter_by(user_id=current_user.id).order_by(Reservation.reservation_date.desc()).all()
    return render_template("student/reservations.html", reservations=items)


@bp.post("/reservations/<int:reservation_id>/cancel")
@login_required
def cancel_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    if reservation.user_id != current_user.id:
        abort(403)
    from app.services.reservation_service import cancel_reservation as cancel
    from flask import flash, redirect, url_for
    try:
        cancel(reservation)
    except ValueError as error:
        flash(str(error), "error")
    else:
        flash("Reservation cancelled.", "success")
    return redirect(url_for("student.reservations"))

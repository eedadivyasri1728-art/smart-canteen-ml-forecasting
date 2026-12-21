import secrets
from datetime import date, datetime, time, timedelta, timezone

from flask import current_app
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import DailyMenu, Meal, Reservation, ReservationItem, TimeSlot
from app.services.clock import local_now

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


class BookingError(ValueError):
    def __init__(self, code, status, message):
        super().__init__(message)
        self.code, self.status, self.message = code, status, message


def _invalid(message="Check your order and try again."):
    return BookingError("VALIDATION_ERROR", 400, message)


def create_reservation(user, payload):
    try:
        target = date.fromisoformat(payload.get("date", ""))
        slot_id = int(payload.get("slot_id"))
    except (TypeError, ValueError):
        raise _invalid("Choose a date and a pickup window.") from None
    items = payload.get("items")
    today = local_now().date()
    if target < today or target > today + timedelta(days=2):
        raise BookingError("INVALID_DATE", 422, "You can book for today or up to two days ahead.")
    if not isinstance(items, list) or not items or len(items) > 5:
        raise _invalid("An order needs between 1 and 5 different dishes.")
    wanted = {}
    for item in items:
        try:
            meal_id, quantity = int(item["meal_id"]), int(item["quantity"])
        except (KeyError, TypeError, ValueError):
            raise _invalid() from None
        if meal_id in wanted or not 1 <= quantity <= 5:
            raise _invalid("Choose between 1 and 5 of each dish.")
        wanted[meal_id] = quantity
    user_id = user.id
    try:
        reservation = _book(user_id, slot_id, target, wanted)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise BookingError("TRY_AGAIN", 409, "We could not save that order. Please try again.") from None
    except Exception:
        db.session.rollback()
        raise
    return reservation


def _book(user_id, slot_id, target, wanted):
    # A write before any read takes the database write lock (a row lock on server
    # databases), so the checks below cannot race another booking for this slot.
    db.session.rollback()
    db.session.execute(update(TimeSlot).where(TimeSlot.id == slot_id).values(capacity=TimeSlot.capacity))
    slot = db.session.get(TimeSlot, slot_id)
    if not slot or not slot.is_active:
        raise BookingError("SLOT_CLOSED", 409, "That pickup window is no longer available.")
    now = local_now()
    if target == now.date() and slot.start_time <= now.time().replace(tzinfo=None):
        raise BookingError("PAST_CUTOFF", 422, "That pickup window has already started. Choose a later one.")
    if Reservation.query.filter_by(user_id=user_id, slot_id=slot_id, reservation_date=target, status="confirmed").first():
        raise BookingError("DUPLICATE_RESERVATION", 409, "You already have an order in this pickup window.")
    booked = Reservation.query.filter(Reservation.slot_id == slot_id, Reservation.reservation_date == target, Reservation.status.in_(["confirmed", "collected"])).count()
    if booked >= slot.capacity:
        raise BookingError("SLOT_FULL", 409, "That pickup window just filled up. Choose another.")
    reservation = Reservation(user_id=user_id, slot_id=slot_id, reservation_date=target, pickup_code="".join(secrets.choice(CODE_ALPHABET) for _ in range(6)))
    for meal_id, quantity in wanted.items():
        menu = DailyMenu.query.filter_by(menu_date=target, meal_id=meal_id).first()
        meal = db.session.get(Meal, meal_id)
        if not menu or not meal or not meal.is_active:
            raise _invalid("A dish in your order is not on the menu for that date.")
        taken = db.session.execute(update(DailyMenu).where(DailyMenu.id == menu.id, DailyMenu.portions_remaining >= quantity).values(portions_remaining=DailyMenu.portions_remaining - quantity))
        if taken.rowcount != 1:
            raise BookingError("OUT_OF_STOCK", 409, f"Not enough {meal.name} left for that order.")
        reservation.items.append(ReservationItem(meal_id=meal_id, quantity=quantity, unit_price=meal.price))
    db.session.add(reservation)
    return reservation


def can_cancel(reservation):
    starts_at = datetime.combine(reservation.reservation_date, reservation.slot.start_time)
    cutoff = timedelta(minutes=current_app.config["CANCEL_CUTOFF_MINUTES"])
    return reservation.status == "confirmed" and local_now().replace(tzinfo=None) <= starts_at - cutoff


def cancel_reservation(reservation):
    if not can_cancel(reservation):
        minutes = current_app.config["CANCEL_CUTOFF_MINUTES"]
        raise BookingError("CANNOT_CANCEL", 409, f"Orders can only be cancelled up to {minutes} minutes before pickup.")
    result = db.session.execute(update(Reservation).where(Reservation.id == reservation.id, Reservation.status == "confirmed").values(status="cancelled", cancelled_at=datetime.now(timezone.utc)))
    if result.rowcount != 1:
        db.session.rollback()
        raise BookingError("CANNOT_CANCEL", 409, "This order has already been updated.")
    for item in reservation.items:
        db.session.execute(update(DailyMenu).where(DailyMenu.menu_date == reservation.reservation_date, DailyMenu.meal_id == item.meal_id).values(portions_remaining=DailyMenu.portions_remaining + item.quantity))
    db.session.commit()

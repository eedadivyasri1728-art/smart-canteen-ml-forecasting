from datetime import datetime, timezone
from decimal import Decimal

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="student")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Meal(db.Model):
    __tablename__ = "meals"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    category = db.Column(db.String(30), nullable=False)
    price = db.Column(db.Numeric(8, 2), nullable=False)
    is_veg = db.Column(db.Boolean, nullable=False, default=True)
    description = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    menu_entries = db.relationship("DailyMenu", back_populates="meal")


class DailyMenu(db.Model):
    __tablename__ = "daily_menu"
    id = db.Column(db.Integer, primary_key=True)
    menu_date = db.Column(db.Date, nullable=False, index=True)
    meal_id = db.Column(db.Integer, db.ForeignKey("meals.id"), nullable=False)
    portions_total = db.Column(db.Integer, nullable=False)
    portions_remaining = db.Column(db.Integer, nullable=False)
    meal = db.relationship("Meal", back_populates="menu_entries")
    __table_args__ = (db.UniqueConstraint("menu_date", "meal_id"),)


class TimeSlot(db.Model):
    __tablename__ = "time_slots"
    id = db.Column(db.Integer, primary_key=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    __table_args__ = (db.UniqueConstraint("start_time", "end_time"),)


class Reservation(db.Model):
    __tablename__ = "reservations"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("time_slots.id"), nullable=False)
    reservation_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(12), nullable=False, default="confirmed")
    pickup_code = db.Column(db.String(6), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    cancelled_at = db.Column(db.DateTime)
    collected_at = db.Column(db.DateTime)
    user = db.relationship("User")
    slot = db.relationship("TimeSlot")
    items = db.relationship("ReservationItem", back_populates="reservation", cascade="all, delete-orphan")
    __table_args__ = (
        db.UniqueConstraint("reservation_date", "pickup_code"),
        db.Index("ix_res_slot_date_status", "slot_id", "reservation_date", "status"),
        db.Index("ix_res_user_date", "user_id", "reservation_date"),
    )

    @property
    def total(self):
        return sum((item.unit_price * item.quantity for item in self.items), Decimal("0"))


class ReservationItem(db.Model):
    __tablename__ = "reservation_items"
    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey("reservations.id", ondelete="CASCADE"), nullable=False)
    meal_id = db.Column(db.Integer, db.ForeignKey("meals.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(8, 2), nullable=False)
    meal = db.relationship("Meal")
    reservation = db.relationship("Reservation", back_populates="items")
    __table_args__ = (db.UniqueConstraint("reservation_id", "meal_id"),)


class DemandHistory(db.Model):
    __tablename__ = "demand_history"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    meal_id = db.Column(db.Integer, db.ForeignKey("meals.id"), nullable=False)
    quantity_sold = db.Column(db.Integer, nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)
    is_exam_week = db.Column(db.Boolean, nullable=False, default=False)
    is_holiday = db.Column(db.Boolean, nullable=False, default=False)
    __table_args__ = (db.UniqueConstraint("date", "meal_id"),)


class SlotLoadHistory(db.Model):
    __tablename__ = "slot_load_history"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("time_slots.id"), nullable=False)
    reservations_count = db.Column(db.Integer, nullable=False, default=0)
    day_of_week = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint("date", "slot_id"),)


class ModelRun(db.Model):
    __tablename__ = "model_runs"
    id = db.Column(db.Integer, primary_key=True)
    model_type = db.Column(db.String(40), nullable=False)
    mae = db.Column(db.Float)
    rmse = db.Column(db.Float)
    r2 = db.Column(db.Float)
    train_rows = db.Column(db.Integer, nullable=False)
    trained_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    artifact_path = db.Column(db.String(255))


class Prediction(db.Model):
    __tablename__ = "predictions"
    id = db.Column(db.Integer, primary_key=True)
    target_date = db.Column(db.Date, nullable=False)
    meal_id = db.Column(db.Integer, db.ForeignKey("meals.id"), nullable=False)
    predicted_qty = db.Column(db.Float, nullable=False)
    model_run_id = db.Column(db.Integer, db.ForeignKey("model_runs.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (db.UniqueConstraint("target_date", "meal_id", "model_run_id"),)

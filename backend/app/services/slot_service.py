from datetime import datetime

from app.extensions import db
from app.models import Reservation, TimeSlot
from app.services.clock import local_now


def get_slots(target_date):
    result = []
    for slot in TimeSlot.query.filter_by(is_active=True).order_by(TimeSlot.start_time).all():
        booked = Reservation.query.filter(Reservation.slot_id == slot.id, Reservation.reservation_date == target_date, Reservation.status.in_(["confirmed", "collected"])).count()
        ratio = booked / slot.capacity
        now = local_now().replace(tzinfo=None)
        closed = target_date < now.date() or (target_date == now.date() and slot.start_time <= now.time())
        result.append({"slot_id": slot.id, "start": slot.start_time.strftime("%H:%M"), "end": slot.end_time.strftime("%H:%M"), "capacity": slot.capacity, "booked": booked, "remaining": max(0, slot.capacity - booked), "load_ratio": round(ratio, 2), "crowd": "low" if ratio < 0.5 else "medium" if ratio <= 0.8 else "high", "recommended": False, "closed": closed})
    open_slots = [item for item in result if item["remaining"] > 0 and not item["closed"]]
    for item in sorted(open_slots, key=lambda entry: entry["load_ratio"])[:2]:
        item["recommended"] = True
    return result

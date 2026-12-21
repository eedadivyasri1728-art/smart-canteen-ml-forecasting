from datetime import datetime
from zoneinfo import ZoneInfo

from flask import current_app


def local_now():
    """Return the current time in the canteen's configured timezone."""
    timezone_name = current_app.config.get("TIMEZONE", "Asia/Kolkata")
    return datetime.now(ZoneInfo(timezone_name))

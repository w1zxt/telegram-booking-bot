import os
from datetime import date

os.environ.setdefault("BOT_TOKEN", "123456:test-token")

from app.services import available_times


def test_available_times_returns_slots_inside_working_day():
    slots = available_times(date(2030, 1, 1), 60, [], "10:00", "12:00")
    assert slots == ["10:00", "10:30", "11:00"]


def test_available_times_excludes_overlapping_bookings():
    busy = [{"starts_at": "2030-01-01T10:30", "ends_at": "2030-01-01T11:30"}]
    slots = available_times(date(2030, 1, 1), 30, busy, "10:00", "12:00")
    assert "10:00" in slots
    assert "10:30" not in slots
    assert "11:00" not in slots
    assert "11:30" in slots

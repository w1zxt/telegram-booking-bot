from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.config import settings


def timezone() -> ZoneInfo:
    return ZoneInfo(settings.timezone)


def parse_clock(value: str) -> time:
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError as exc:
        raise ValueError("Время должно быть в формате ЧЧ:ММ.") from exc


def available_times(day: date, duration: int, busy, opening: str, closing: str) -> list[str]:
    start_time = parse_clock(opening)
    end_time = parse_clock(closing)
    cursor = datetime.combine(day, start_time, tzinfo=timezone())
    close_at = datetime.combine(day, end_time, tzinfo=timezone())
    now = datetime.now(timezone())
    step = timedelta(minutes=settings.slot_step_minutes)
    service_duration = timedelta(minutes=duration)
    result: list[str] = []

    while cursor + service_duration <= close_at:
        finish = cursor + service_duration
        if cursor > now and all(
            finish <= datetime.fromisoformat(item["starts_at"]).replace(tzinfo=timezone())
            or cursor >= datetime.fromisoformat(item["ends_at"]).replace(tzinfo=timezone())
            for item in busy
        ):
            result.append(cursor.strftime("%H:%M"))
        cursor += step
    return result

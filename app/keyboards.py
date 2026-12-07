from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.config import settings


def services_keyboard(services) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for service in services:
        builder.button(
            text=f"{service['name']} — {service['price']} ₽ · {service['duration_minutes']} мин",
            callback_data=f"service:{service['id']}",
        )
    builder.adjust(1)
    return builder.as_markup()


def dates_keyboard(days_ahead: int, service_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    today = datetime.now(ZoneInfo(settings.timezone)).date()
    for offset in range(days_ahead):
        day = today + timedelta(days=offset)
        builder.button(
            text=day.strftime("%d.%m.%Y"),
            callback_data=f"date:{service_id}:{day.isoformat()}",
        )
    builder.adjust(3)
    return builder.as_markup()


def times_keyboard(times: list[str], service_id: int, day: date) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for value in times:
        builder.button(
            text=value,
            callback_data=f"time:{service_id}:{day.isoformat()}:{value}",
        )
    builder.adjust(3)
    return builder.as_markup()


def cancel_keyboard(bookings) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for booking in bookings:
        starts = booking["starts_at"].replace("T", " ")
        builder.button(
            text=f"#{booking['id']} · {starts} · {booking['service_name']}",
            callback_data=f"cancel:{booking['id']}",
        )
    builder.adjust(1)
    return builder.as_markup()

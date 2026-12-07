from datetime import date, datetime, timedelta

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.config import settings
from app.database import Database
from app.keyboards import cancel_keyboard, dates_keyboard, services_keyboard, times_keyboard
from app.services import available_times, timezone

router = Router()


@router.message(Command("book"))
async def book_command(message: Message, db: Database) -> None:
    services = await db.get_services()
    if not services:
        await message.answer("Пока нет доступных услуг.")
        return
    await message.answer("Выберите услугу:", reply_markup=services_keyboard(services))


@router.callback_query(F.data.startswith("service:"))
async def choose_service(callback: CallbackQuery, db: Database) -> None:
    service_id = int(callback.data.split(":", 1)[1])
    service = await db.get_service(service_id)
    if not service:
        await callback.answer("Услуга больше недоступна.", show_alert=True)
        return
    await callback.message.edit_text(
        f"Вы выбрали: <b>{service['name']}</b>.\nТеперь выберите дату:",
        reply_markup=dates_keyboard(settings.booking_days_ahead, service_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("date:"))
async def choose_date(callback: CallbackQuery, db: Database) -> None:
    _, service_id_raw, day_raw = callback.data.split(":", 2)
    service_id = int(service_id_raw)
    selected = date.fromisoformat(day_raw)
    today = datetime.now(timezone()).date()
    if selected < today or selected > today + timedelta(days=settings.booking_days_ahead - 1):
        await callback.answer("Эта дата недоступна.", show_alert=True)
        return

    service = await db.get_service(service_id)
    if not service:
        await callback.answer("Услуга больше недоступна.", show_alert=True)
        return

    busy = await db.get_booked_for_day(selected)
    times = available_times(
        selected, service["duration_minutes"], busy,
        settings.opening_time, settings.closing_time,
    )
    if not times:
        await callback.answer("На эту дату свободного времени нет.", show_alert=True)
        return

    await callback.message.edit_text(
        f"Услуга: <b>{service['name']}</b>\n"
        f"Дата: <b>{selected.strftime('%d.%m.%Y')}</b>\nВыберите время:",
        reply_markup=times_keyboard(times, service_id, selected),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("time:"))
async def choose_time(callback: CallbackQuery, db: Database) -> None:
    _, service_id_raw, day_raw, clock = callback.data.split(":", 3)
    service_id = int(service_id_raw)
    selected_day = date.fromisoformat(day_raw)
    selected_time = datetime.strptime(clock, "%H:%M").time()
    starts_at = datetime.combine(selected_day, selected_time, tzinfo=timezone())
    today = datetime.now(timezone()).date()
    if selected_day < today or selected_day > today + timedelta(days=settings.booking_days_ahead - 1):
        await callback.answer("Эта дата больше недоступна.", show_alert=True)
        return

    service = await db.get_service(service_id)
    if not service:
        await callback.answer("Услуга больше недоступна.", show_alert=True)
        return

    busy = await db.get_booked_for_day(selected_day)
    valid_times = available_times(
        selected_day, service["duration_minutes"], busy,
        settings.opening_time, settings.closing_time,
    )
    if clock not in valid_times:
        await callback.answer("Это время уже недоступно. Выберите другое.", show_alert=True)
        if valid_times:
            await callback.message.edit_reply_markup(
                reply_markup=times_keyboard(valid_times, service_id, selected_day)
            )
        return

    ends_at = starts_at + timedelta(minutes=service["duration_minutes"])
    booking_id = await db.create_booking(
        user_id=callback.from_user.id,
        username=callback.from_user.username,
        full_name=callback.from_user.full_name,
        service_id=service_id,
        starts_at=starts_at,
        ends_at=ends_at,
    )
    if booking_id is None:
        await callback.answer("Это время уже заняли. Выберите другое.", show_alert=True)
        busy = await db.get_booked_for_day(selected_day)
        times = available_times(
            selected_day, service["duration_minutes"], busy,
            settings.opening_time, settings.closing_time,
        )
        if times:
            await callback.message.edit_reply_markup(
                reply_markup=times_keyboard(times, service_id, selected_day)
            )
        return

    await callback.message.edit_text(
        "Вы успешно записаны!\n\n"
        f"Услуга: <b>{service['name']}</b>\n"
        f"Дата и время: <b>{starts_at.strftime('%d.%m.%Y %H:%M')}</b>\n"
        f"Стоимость: <b>{service['price']} ₽</b>\n"
        f"Номер записи: <b>#{booking_id}</b>"
    )
    await callback.answer("Запись создана.")
    for admin_id in settings.admin_ids:
        try:
            await callback.bot.send_message(
                admin_id,
                f"Новая запись #{booking_id}\n"
                f"Клиент: {callback.from_user.full_name} "
                f"(ID {callback.from_user.id})\n"
                f"Услуга: {service['name']}\n"
                f"Время: {starts_at.strftime('%d.%m.%Y %H:%M')}",
            )
        except Exception:
            pass


@router.message(Command("mybookings"))
async def my_bookings(message: Message, db: Database) -> None:
    rows = await db.get_user_bookings(message.from_user.id)
    if not rows:
        await message.answer("У вас пока нет активных записей.")
        return
    lines = [
        f"#{row['id']} · {row['starts_at'].replace('T', ' ')} · "
        f"{row['service_name']} · {row['price']} ₽"
        for row in rows
    ]
    await message.answer("\n".join(lines))


@router.message(Command("cancel"))
async def cancel_command(message: Message, db: Database) -> None:
    rows = await db.get_user_bookings(message.from_user.id)
    if not rows:
        await message.answer("У вас нет активных записей для отмены.")
        return
    await message.answer("Выберите запись для отмены:", reply_markup=cancel_keyboard(rows))


@router.callback_query(F.data.startswith("cancel:"))
async def cancel_booking(callback: CallbackQuery, db: Database) -> None:
    booking_id = int(callback.data.split(":", 1)[1])
    changed = await db.cancel_booking(booking_id, callback.from_user.id)
    if not changed:
        await callback.answer("Запись не найдена или уже отменена.", show_alert=True)
        return
    await callback.message.edit_text("Запись отменена.")
    await callback.answer("Готово.")
    for admin_id in settings.admin_ids:
        try:
            await callback.bot.send_message(
                admin_id,
                f"Клиент отменил запись #{booking_id} (ID: {callback.from_user.id}).",
            )
        except Exception:
            pass

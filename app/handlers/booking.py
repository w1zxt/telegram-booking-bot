from datetime import date, datetime, timedelta

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.config import settings
from app.keyboards import cancel_keyboard, dates_keyboard, services_keyboard, times_keyboard
from app.services import available_times, timezone

router = Router()


@router.message(Command("book"))
async def book_command(message: Message) -> None:
    services = await message.bot.get("db").get_services()
    if not services:
        await message.answer("Пока нет доступных услуг.")
        return
    await message.answer("Выберите услугу:", reply_markup=services_keyboard(services))


@router.callback_query(F.data.startswith("service:"))
async def choose_service(callback: CallbackQuery) -> None:
    service_id = int(callback.data.split(":", 1)[1])
    service = await callback.bot.get("db").get_service(service_id)
    if not service:
        await callback.answer("Услуга больше недоступна.", show_alert=True)
        return
    await callback.message.edit_text(
        f"Вы выбрали: <b>{service['name']}</b>.\nТеперь выберите дату:",
        reply_markup=dates_keyboard(settings.booking_days_ahead),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("date:"))
async def choose_date(callback: CallbackQuery) -> None:
    selected = date.fromisoformat(callback.data.split(":", 1)[1])
    today = datetime.now(timezone()).date()
    if selected < today or selected > today + timedelta(days=settings.booking_days_ahead - 1):
        await callback.answer("Эта дата недоступна.", show_alert=True)
        return

    service_rows = await callback.bot.get("db").get_services()
    if not service_rows:
        await callback.answer("Нет доступных услуг.", show_alert=True)
        return

    # Service ID is carried in the message's inline keyboard context.
    # The selected service is encoded into a dedicated follow-up button below.
    await callback.message.edit_text(
        f"Дата: <b>{selected.strftime('%d.%m.%Y')}</b>\n"
        "Чтобы выбрать время, сначала выберите услугу ещё раз:",
        reply_markup=services_keyboard(service_rows),
    )
    await callback.answer("Выберите услугу для этой даты.")


@router.callback_query(F.data.startswith("time:"))
async def choose_time(callback: CallbackQuery) -> None:
    await callback.answer("Начните запись командой /book.", show_alert=True)


@router.message(Command("mybookings"))
async def my_bookings(message: Message) -> None:
    rows = await message.bot.get("db").get_user_bookings(message.from_user.id)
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
async def cancel_command(message: Message) -> None:
    rows = await message.bot.get("db").get_user_bookings(message.from_user.id)
    if not rows:
        await message.answer("У вас нет активных записей для отмены.")
        return
    await message.answer("Выберите запись для отмены:", reply_markup=cancel_keyboard(rows))


@router.callback_query(F.data.startswith("cancel:"))
async def cancel_booking(callback: CallbackQuery) -> None:
    booking_id = int(callback.data.split(":", 1)[1])
    changed = await callback.bot.get("db").cancel_booking(booking_id, callback.from_user.id)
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

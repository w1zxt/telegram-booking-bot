from datetime import datetime

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings
from app.database import Database
from app.services import timezone

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


@router.message(Command("today"))
async def today_command(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    rows = await db.get_day_bookings(datetime.now(timezone()).date())
    if not rows:
        await message.answer("На сегодня записей нет.")
        return
    lines = []
    for row in rows:
        username = f"@{row['username']}" if row["username"] else row["full_name"]
        lines.append(
            f"#{row['id']} · {row['starts_at'][11:]}–{row['ends_at'][11:]} · "
            f"{row['service_name']} · {username} · ID {row['user_id']}"
        )
    await message.answer("<b>Записи на сегодня:</b>\n" + "\n".join(lines))


@router.message(Command("addservice"))
async def add_service_command(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    raw = message.text.partition(" ")[2]
    try:
        name, price, duration = [part.strip() for part in raw.split("|")]
        price_value = int(price)
        duration_value = int(duration)
        if not name or price_value < 0 or duration_value <= 0:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer(
            "Формат: /addservice Название | Цена | Длительность\n"
            "Пример: /addservice Стрижка | 1200 | 60"
        )
        return
    await db.add_service(name, price_value, duration_value)
    await message.answer(f"Услуга <b>{name}</b> добавлена.")


@router.message(Command("services_admin"))
async def admin_services(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    rows = await db.get_all_services()
    if not rows:
        await message.answer("Услуг пока нет.")
        return
    lines = [
        f"ID {row['id']} · {row['name']} · {row['price']} ₽ · "
        f"{row['duration_minutes']} мин. · {'активна' if row['active'] else 'отключена'}"
        for row in rows
    ]
    await message.answer("\n".join(lines))


@router.message(Command("delservice"))
async def delete_service(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    try:
        service_id = int(message.text.partition(" ")[2].strip())
    except ValueError:
        await message.answer("Формат: /delservice ID")
        return
    changed = await db.deactivate_service(service_id)
    await message.answer("Услуга отключена." if changed else "Активная услуга не найдена.")


@router.message(Command("sethours"))
async def set_hours(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return
    await message.answer(
        "Рабочие часы задаются в .env: OPENING_TIME и CLOSING_TIME. "
        "После изменения перезапустите бота."
    )


@router.message(Command("stats"))
async def stats(message: Message, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    row = await db.get_stats()
    await message.answer(
        f"Всего записей: {row['total'] or 0}\n"
        f"Активных записей: {row['active'] or 0}"
    )

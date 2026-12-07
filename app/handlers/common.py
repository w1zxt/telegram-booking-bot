from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.config import settings
from app.database import Database

router = Router()


@router.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer(
        f"Здравствуйте! Это бот записи в <b>{settings.business_name}</b>.\n\n"
        "Доступные команды:\n"
        "/book — записаться\n"
        "/services — список услуг\n"
        "/mybookings — мои записи\n"
        "/cancel — отменить запись"
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "/book — выбрать услугу, дату и время\n"
        "/services — посмотреть услуги\n"
        "/mybookings — посмотреть свои записи\n"
        "/cancel — отменить запись"
    )


@router.message(Command("services"))
async def services_command(message: Message, db: Database) -> None:
    services = await db.get_services()
    if not services:
        await message.answer("Сейчас услуги не добавлены.")
        return
    lines = [
        f"• <b>{item['name']}</b> — {item['price']} ₽, {item['duration_minutes']} мин."
        for item in services
    ]
    await message.answer("\n".join(lines))

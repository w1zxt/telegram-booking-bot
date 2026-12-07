import asyncio
import logging

from app.config import settings
from app.database import Database
from app.handlers import admin, booking, common
from app.loader import bot, dp


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    database = Database(settings.database_path)
    await database.connect()
    await database.seed_services()

    dp["db"] = database
    dp.include_router(common.router)
    dp.include_router(booking.router)
    dp.include_router(admin.router)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await database.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())

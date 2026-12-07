import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _parse_admin_ids(value: str) -> set[int]:
    result: set[int] = set()
    for item in value.split(","):
        item = item.strip()
        if item:
            try:
                result.add(int(item))
            except ValueError as exc:
                raise ValueError(f"Invalid Telegram user ID: {item}") from exc
    return result


@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_ids: set[int]
    timezone: str
    database_path: str
    business_name: str
    opening_time: str
    closing_time: str
    slot_step_minutes: int
    booking_days_ahead: int


def load_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "123456:replace_me":
        raise RuntimeError("Set a valid BOT_TOKEN in the .env file.")

    step = int(os.getenv("SLOT_STEP_MINUTES", "30"))
    days = int(os.getenv("BOOKING_DAYS_AHEAD", "14"))
    if step <= 0 or days <= 0:
        raise ValueError("SLOT_STEP_MINUTES and BOOKING_DAYS_AHEAD must be positive.")

    database_path = os.getenv("DATABASE_PATH", "data/bookings.sqlite3")
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)

    return Settings(
        bot_token=token,
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        timezone=os.getenv("TIMEZONE", "Europe/Moscow"),
        database_path=database_path,
        business_name=os.getenv("BUSINESS_NAME", "Моя студия"),
        opening_time=os.getenv("OPENING_TIME", "10:00"),
        closing_time=os.getenv("CLOSING_TIME", "20:00"),
        slot_step_minutes=step,
        booking_days_ahead=days,
    )


settings = load_settings()

from datetime import date, datetime, timedelta
from pathlib import Path

import aiosqlite


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self.connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = await aiosqlite.connect(self.path)
        self.connection.row_factory = aiosqlite.Row
        await self.connection.execute("PRAGMA foreign_keys = ON")
        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price INTEGER NOT NULL,
                duration_minutes INTEGER NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            )
        """)
        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT NOT NULL,
                service_id INTEGER NOT NULL REFERENCES services(id),
                starts_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL
            )
        """)
        await self.connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_bookings_start ON bookings(starts_at, status)"
        )
        await self.connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_bookings_user ON bookings(user_id, status)"
        )
        await self.connection.commit()

    async def close(self) -> None:
        if self.connection:
            await self.connection.close()
            self.connection = None

    def _db(self) -> aiosqlite.Connection:
        if self.connection is None:
            raise RuntimeError("Database is not connected.")
        return self.connection

    async def seed_services(self) -> None:
        db = self._db()
        cursor = await db.execute("SELECT COUNT(*) AS count FROM services")
        row = await cursor.fetchone()
        if row["count"] == 0:
            await db.executemany(
                "INSERT INTO services(name, price, duration_minutes) VALUES (?, ?, ?)",
                [
                    ("Консультация", 1000, 30),
                    ("Основная услуга", 2000, 60),
                ],
            )
            await db.commit()

    async def get_services(self):
        cursor = await self._db().execute(
            "SELECT id, name, price, duration_minutes FROM services WHERE active = 1 ORDER BY id"
        )
        return await cursor.fetchall()

    async def get_all_services(self):
        cursor = await self._db().execute(
            "SELECT id, name, price, duration_minutes, active FROM services ORDER BY id"
        )
        return await cursor.fetchall()

    async def add_service(self, name: str, price: int, duration: int) -> None:
        await self._db().execute(
            "INSERT INTO services(name, price, duration_minutes) VALUES (?, ?, ?)",
            (name, price, duration),
        )
        await self._db().commit()

    async def deactivate_service(self, service_id: int) -> bool:
        cursor = await self._db().execute(
            "UPDATE services SET active = 0 WHERE id = ? AND active = 1", (service_id,)
        )
        await self._db().commit()
        return cursor.rowcount > 0

    async def get_service(self, service_id: int):
        cursor = await self._db().execute(
            "SELECT id, name, price, duration_minutes FROM services WHERE id = ? AND active = 1",
            (service_id,),
        )
        return await cursor.fetchone()

    async def get_booked_for_day(self, day: date):
        start = datetime.combine(day, datetime.min.time()).isoformat(timespec="minutes")
        end = (datetime.combine(day, datetime.min.time()) + timedelta(days=1)).isoformat(timespec="minutes")
        cursor = await self._db().execute(
            """SELECT starts_at, ends_at FROM bookings
               WHERE status = 'active' AND starts_at >= ? AND starts_at < ?""",
            (start, end),
        )
        return await cursor.fetchall()

    async def create_booking(
        self, user_id: int, username: str | None, full_name: str,
        service_id: int, starts_at: datetime, ends_at: datetime,
    ) -> int | None:
        db = self._db()
        await db.execute("BEGIN IMMEDIATE")
        try:
            cursor = await db.execute(
                """SELECT id FROM bookings
                   WHERE status = 'active' AND starts_at < ? AND ends_at > ?""",
                (ends_at.isoformat(timespec="minutes"), starts_at.isoformat(timespec="minutes")),
            )
            if await cursor.fetchone():
                await db.rollback()
                return None
            cursor = await db.execute(
                """INSERT INTO bookings(
                    user_id, username, full_name, service_id, starts_at, ends_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    user_id, username, full_name, service_id,
                    starts_at.isoformat(timespec="minutes"),
                    ends_at.isoformat(timespec="minutes"),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            await db.commit()
            return cursor.lastrowid
        except Exception:
            await db.rollback()
            raise

    async def get_user_bookings(self, user_id: int):
        cursor = await self._db().execute(
            """SELECT b.id, b.starts_at, b.ends_at, s.name AS service_name, s.price
               FROM bookings b JOIN services s ON s.id = b.service_id
               WHERE b.user_id = ? AND b.status = 'active'
               ORDER BY b.starts_at""",
            (user_id,),
        )
        return await cursor.fetchall()

    async def cancel_booking(self, booking_id: int, user_id: int | None = None) -> bool:
        query = "UPDATE bookings SET status = 'cancelled' WHERE id = ? AND status = 'active'"
        params: tuple = (booking_id,)
        if user_id is not None:
            query += " AND user_id = ?"
            params = (booking_id, user_id)
        cursor = await self._db().execute(query, params)
        await self._db().commit()
        return cursor.rowcount > 0

    async def get_day_bookings(self, day: date):
        start = datetime.combine(day, datetime.min.time()).isoformat(timespec="minutes")
        end = (datetime.combine(day, datetime.min.time()) + timedelta(days=1)).isoformat(timespec="minutes")
        cursor = await self._db().execute(
            """SELECT b.id, b.user_id, b.username, b.full_name, b.starts_at, b.ends_at,
                      s.name AS service_name, s.price
               FROM bookings b JOIN services s ON s.id = b.service_id
               WHERE b.status = 'active' AND b.starts_at >= ? AND b.starts_at < ?
               ORDER BY b.starts_at""",
            (start, end),
        )
        return await cursor.fetchall()

    async def get_stats(self):
        cursor = await self._db().execute(
            """SELECT COUNT(*) AS total,
                      SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active
               FROM bookings"""
        )
        return await cursor.fetchone()

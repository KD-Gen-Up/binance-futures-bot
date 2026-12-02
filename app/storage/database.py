from pathlib import Path
import aiosqlite


class Database:
    def __init__(self, path: str):
        self.path = path

    async def initialize(self):
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL, side TEXT NOT NULL,
                    entry REAL NOT NULL, stop_loss REAL NOT NULL,
                    take_profit REAL NOT NULL, candle_time TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS uq_signal_candle
                ON signals(symbol, side, candle_time)
            """)
            await db.commit()

    async def add_signal(self, signal) -> int | None:
        async with aiosqlite.connect(self.path) as db:
            try:
                cur = await db.execute(
                    """INSERT INTO signals(symbol, side, entry, stop_loss, take_profit, candle_time)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (signal.symbol, signal.side, signal.entry, signal.stop_loss,
                     signal.take_profit, signal.candle_time),
                )
                await db.commit()
                return cur.lastrowid
            except aiosqlite.IntegrityError:
                return None

    async def get_signal(self, signal_id: int):
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM signals WHERE id=?", (signal_id,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def set_status(self, signal_id: int, status: str):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE signals SET status=? WHERE id=?", (status, signal_id))
            await db.commit()

    async def expire_pending(self, signal_id: int):
        await self.set_status(signal_id, "EXPIRED")

import asyncio
import logging

from app.config import get_settings
from app.exchange.client import create_exchange
from app.exchange.market_data import fetch_closed_candles
from app.execution.orders import execute_approved_signal
from app.notifications.telegram import TelegramController
from app.storage.database import Database
from app.strategy.signals import generate_signal


async def main():
    settings = get_settings()
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
    if not settings.telegram_bot_token or not settings.telegram_allowed_user_id:
        raise RuntimeError("Configure TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_USER_ID in .env")

    db = Database(settings.database_path)
    await db.initialize()
    client = await create_exchange(settings)

    async def executor(signal):
        if not settings.trading_enabled:
            return "TRADING_ENABLED=false: сигнал подтверждён, но ордера не отправлены."
        return await execute_approved_signal(
            client, settings, signal, dry_run=settings.dry_run
        )

    telegram = TelegramController(settings, db, executor)
    polling = asyncio.create_task(telegram.run())
    last_candle: dict[str, str] = {}

    try:
        while not polling.done():
            if not telegram.paused:
                for symbol in settings.symbol_list():
                    try:
                        candles = await fetch_closed_candles(
                            client, symbol, settings.interval, settings.candle_limit
                        )
                        if candles.empty:
                            continue
                        candle_time = str(candles.iloc[-1]["open_time"])
                        if last_candle.get(symbol) == candle_time:
                            continue
                        last_candle[symbol] = candle_time
                        signal = generate_signal(symbol, candles, settings)
                        if signal:
                            signal_id = await db.add_signal(signal)
                            if signal_id is not None:
                                await telegram.send_signal(signal, signal_id)
                    except Exception:
                        logging.exception("Scan failed for %s", symbol)
            await asyncio.sleep(settings.scan_interval_seconds)
    finally:
        polling.cancel()
        await telegram.close()
        await client.close_connection()


if __name__ == "__main__":
    asyncio.run(main())

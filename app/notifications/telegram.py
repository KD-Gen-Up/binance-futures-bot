import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

log = logging.getLogger(__name__)


class TelegramController:
    def __init__(self, settings, database, executor):
        self.settings = settings
        self.database = database
        self.executor = executor
        self.bot = Bot(settings.telegram_bot_token)
        self.dp = Dispatcher()
        self.paused = False
        self._register_handlers()

    def _authorized(self, user_id: int) -> bool:
        return user_id == self.settings.telegram_allowed_user_id and user_id != 0

    def _register_handlers(self):
        @self.dp.message(Command("start", "help"))
        async def help_handler(message: Message):
            if self._authorized(message.from_user.id):
                await message.answer("Команды: /status, /pause, /resume. Новые сделки требуют подтверждения кнопкой.")

        @self.dp.message(Command("status"))
        async def status_handler(message: Message):
            if not self._authorized(message.from_user.id):
                return
            if not self.settings.trading_enabled:
                mode = "SIGNALS ONLY — ордера отключены"
            else:
                mode = "DRY RUN" if self.settings.dry_run else "TESTNET ORDERS"
            await message.answer(f"Сканирование: {'пауза' if self.paused else 'включено'}. Режим: {mode}.")

        @self.dp.message(Command("pause"))
        async def pause_handler(message: Message):
            if self._authorized(message.from_user.id):
                self.paused = True
                await message.answer("Сканирование приостановлено.")

        @self.dp.message(Command("resume"))
        async def resume_handler(message: Message):
            if self._authorized(message.from_user.id):
                self.paused = False
                await message.answer("Сканирование возобновлено.")

        @self.dp.callback_query(F.data.startswith("approve:"))
        async def approve_handler(callback: CallbackQuery):
            if not self._authorized(callback.from_user.id):
                await callback.answer("Нет доступа", show_alert=True)
                return
            signal_id = int(callback.data.split(":", 1)[1])
            claimed = await self.database.claim_pending_signal(signal_id, ttl_minutes=5)
            if not claimed:
                await callback.answer("Сигнал уже обработан или устарел (срок — 5 минут)", show_alert=True)
                await callback.message.edit_reply_markup(reply_markup=None)
                return
            signal = await self.database.get_signal(signal_id)
            if not signal:
                await self.database.set_status(signal_id, "FAILED")
                await callback.answer("Сигнал не найден", show_alert=True)
                return
            try:
                result = await self.executor(signal)
                await self.database.set_status(signal_id, "EXECUTED")
                await callback.message.edit_reply_markup(reply_markup=None)
                await callback.message.answer(result)
                await callback.answer("Обработано")
            except Exception as exc:
                log.exception("Trade execution failed")
                await self.database.set_status(signal_id, "FAILED")
                await callback.answer("Ошибка исполнения", show_alert=True)
                await callback.message.answer(f"Исполнение не удалось: {type(exc).__name__}: {exc}")

        @self.dp.callback_query(F.data.startswith("reject:"))
        async def reject_handler(callback: CallbackQuery):
            if not self._authorized(callback.from_user.id):
                await callback.answer("Нет доступа", show_alert=True)
                return
            signal_id = int(callback.data.split(":", 1)[1])
            signal = await self.database.get_signal(signal_id)
            if signal and signal["status"] == "PENDING":
                await self.database.set_status(signal_id, "REJECTED")
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.answer("Сигнал отклонён")

    async def send_signal(self, signal, signal_id: int):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve:{signal_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject:{signal_id}"),
        ]])
        message = (
            f"Сигнал {signal.side} — {signal.symbol}\n"
            f"Вход: {signal.entry:.6g}\nСтоп: {signal.stop_loss:.6g}\n"
            f"Цель: {signal.take_profit:.6g}\nATR: {signal.atr:.6g}\n"
            f"Причина: {signal.reason}\n\n"
            "Кнопка подтверждения действует 5 минут. Ордеры отправляются только при включённом режиме Testnet."
        )
        await self.bot.send_message(self.settings.telegram_allowed_user_id, message, reply_markup=keyboard)

    async def run(self):
        await self.dp.start_polling(self.bot)

    async def close(self):
        await self.bot.session.close()

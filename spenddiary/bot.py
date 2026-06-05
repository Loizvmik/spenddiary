from __future__ import annotations

import logging
import os
import tempfile
from datetime import date
from decimal import Decimal

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, Message, ReplyKeyboardMarkup

from spenddiary.config import Settings
from spenddiary.date_filters import parse_period_input
from spenddiary.llm_client import OpenRouterClient
from spenddiary.models import WriteMode
from spenddiary.service import render_transactions_for_user, validate_transactions
from spenddiary.sheets_repository import SheetsRepository
from spenddiary.time_utils import now_tz
from spenddiary.transcription import GroqTranscriber
from spenddiary.workflow import persist_by_mode


class AppContext:
    def __init__(self, settings: Settings, repo: SheetsRepository, llm: OpenRouterClient, transcriber: GroqTranscriber) -> None:
        self.settings = settings
        self.repo = repo
        self.llm = llm
        self.transcriber = transcriber


def mode_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Подтверждение", callback_data="mode:confirmation")],
            [InlineKeyboardButton(text="Автозапись", callback_data="mode:autowrite")],
        ]
    )


def confirm_keyboard(pending_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Сохранить", callback_data=f"pending:save:{pending_id}")],
            [InlineKeyboardButton(text="Отменить", callback_data=f"pending:cancel:{pending_id}")],
        ]
    )


def report_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Сумма по категориям", callback_data="report:categories")],
            [InlineKeyboardButton(text="Сводка за период", callback_data="report:period")],
        ]
    )


def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Старт"), KeyboardButton(text="Категории")],
            [KeyboardButton(text="Режим"), KeyboardButton(text="Сводка")],
        ],
        resize_keyboard=True,
    )


def render_category_totals(totals: dict[str, Decimal], start_date: date | None = None, end_date: date | None = None) -> str:
    if not totals:
        return "Пока нет операций для отчета."
    overall = sum(totals.values(), Decimal("0"))
    header = "Сумма по категориям (доходы - расходы):"
    if start_date and end_date:
        header += f"\nПериод: {start_date.isoformat()} - {end_date.isoformat()}"
    lines: list[str] = [header]
    for category, total in sorted(totals.items(), key=lambda item: item[0].lower()):
        lines.append(f"- {category}: {total}")
    lines.append(f"\nОбщая сумма: {overall}")
    return "\n".join(lines)


def build_dispatcher(ctx: AppContext) -> Dispatcher:
    dp = Dispatcher()
    pending_period_input: set[int] = set()

    @dp.message(Command("start"))
    async def start_handler(message: Message) -> None:
        user = message.from_user
        if user is None:
            return
        now = now_tz(ctx.settings.tz)
        ctx.repo.upsert_user(user.id, user.username, now)
        categories = ctx.repo.get_active_categories(user.id)
        msg = f"Ваш user_id: {user.id}\nРежим по умолчанию: confirmation."
        if categories:
            msg += f"\nАктивных категорий: {len(categories)}."
        else:
            msg += "\nКатегории не найдены. Добавьте категории в таблицу Google Sheets (tab categories) для этого user_id."
        await message.answer(msg, reply_markup=main_keyboard())

    @dp.message(Command("categories"))
    async def categories_handler(message: Message) -> None:
        user = message.from_user
        if user is None:
            return
        categories = ctx.repo.get_active_categories(user.id)
        if not categories:
            await message.answer("Категории не найдены. Добавьте их в Google Sheets для вашего user_id.")
            return
        await message.answer("Ваши категории:\n" + "\n".join(f"- {c}" for c in categories))

    @dp.message(Command("mode"))
    async def mode_handler(message: Message) -> None:
        await message.answer("Выберите режим записи:", reply_markup=mode_keyboard())

    @dp.message(Command("summary"))
    async def summary_handler(message: Message) -> None:
        await message.answer("Выберите тип сводки:", reply_markup=report_keyboard())

    @dp.message(F.text == "Старт")
    async def start_button_handler(message: Message) -> None:
        await start_handler(message)

    @dp.message(F.text == "Категории")
    async def categories_button_handler(message: Message) -> None:
        await categories_handler(message)

    @dp.message(F.text == "Режим")
    async def mode_button_handler(message: Message) -> None:
        await mode_handler(message)

    @dp.message(F.text == "Сводка")
    async def summary_button_handler(message: Message) -> None:
        await summary_handler(message)

    @dp.callback_query(F.data.startswith("mode:"))
    async def mode_callback(call: CallbackQuery) -> None:
        user = call.from_user
        mode = call.data.split(":", 1)[1]
        if mode not in {WriteMode.confirmation.value, WriteMode.autowrite.value}:
            await call.answer("Неизвестный режим", show_alert=True)
            return
        now = now_tz(ctx.settings.tz)
        ctx.repo.set_user_mode(user.id, WriteMode(mode), now)
        await call.message.answer(f"Режим обновлен: {mode}")
        await call.answer()

    @dp.callback_query(F.data == "report:categories")
    async def report_categories_callback(call: CallbackQuery) -> None:
        user = call.from_user
        totals = ctx.repo.get_category_totals(user.id)
        if call.message is not None:
            await call.message.answer(render_category_totals(totals))
        await call.answer()

    @dp.callback_query(F.data == "report:period")
    async def report_period_callback(call: CallbackQuery) -> None:
        user = call.from_user
        pending_period_input.add(user.id)
        if call.message is not None:
            await call.message.answer("Введите период двумя датами: `YYYY-MM-DD YYYY-MM-DD`", parse_mode="Markdown")
        await call.answer()

    @dp.callback_query(F.data.startswith("pending:"))
    async def pending_callback(call: CallbackQuery) -> None:
        user = call.from_user
        _, action, pending_id = call.data.split(":", 2)
        pending = ctx.repo.get_pending(pending_id, user.id)
        if pending is None:
            await call.answer("Черновик не найден", show_alert=True)
            return
        now = now_tz(ctx.settings.tz)
        if action == "save":
            ctx.repo.add_transactions(user.id, pending.txs, pending.source, pending.raw_text, now)
            ctx.repo.update_pending_status(pending_id, user.id, "saved")
            await call.message.answer("Операции сохранены.")
        elif action == "cancel":
            ctx.repo.update_pending_status(pending_id, user.id, "cancelled")
            await call.message.answer("Сохранение отменено.")
        await call.answer()

    async def process_text(user_id: int, text: str, source: str, reply: Message) -> None:
        categories = ctx.repo.get_active_categories(user_id)
        if not categories:
            await reply.answer("Нет активных категорий. Добавьте их в Google Sheets и повторите.")
            return
        now = now_tz(ctx.settings.tz)
        try:
            txs = ctx.llm.parse_transactions(text, categories)
        except Exception:
            logging.exception("Failed to parse transactions from LLM response")
            await reply.answer("Не удалось разобрать ответ модели. Попробуйте переформулировать сообщение.")
            return
        if not txs:
            await reply.answer("Не удалось извлечь операции из сообщения.")
            return
        try:
            txs = validate_transactions(txs, categories, now)
        except ValueError as exc:
            await reply.answer(f"Ошибка валидации операции: {exc}")
            return
        mode = ctx.repo.get_user_mode(user_id)
        result = persist_by_mode(ctx.repo, user_id, mode, txs, source, text, now)
        if result.mode == WriteMode.autowrite:
            await reply.answer("Сохранено:\n" + render_transactions_for_user(txs))
            return

        pending_id = result.pending_id
        await reply.answer(
            "Распознаны операции:\n"
            + render_transactions_for_user(txs)
            + "\n\nПодтвердите сохранение.",
            reply_markup=confirm_keyboard(pending_id),
        )

    @dp.message(F.voice)
    async def voice_handler(message: Message, bot: Bot) -> None:
        user = message.from_user
        if user is None or message.voice is None:
            return
        await message.answer("Принял голосовое, обрабатываю...")
        file = await bot.get_file(message.voice.file_id)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".ogg") as tmp:
            await bot.download_file(file.file_path, destination=tmp)
            temp_path = tmp.name
        try:
            text = ctx.transcriber.transcribe(temp_path)
        except Exception:
            logging.exception("Voice transcription failed")
            await message.answer("Не удалось обработать голосовое. Отправьте эту же операцию текстом.")
            return
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
        if not text:
            await message.answer("Не удалось распознать голосовое сообщение.")
            return
        await process_text(user.id, text, "voice", message)

    @dp.message(F.audio)
    async def audio_handler(message: Message, bot: Bot) -> None:
        user = message.from_user
        if user is None or message.audio is None:
            return
        await message.answer("Принял аудио, обрабатываю...")
        file = await bot.get_file(message.audio.file_id)
        suffix = ".m4a"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            await bot.download_file(file.file_path, destination=tmp)
            temp_path = tmp.name
        try:
            text = ctx.transcriber.transcribe(temp_path)
        except Exception:
            logging.exception("Audio transcription failed")
            await message.answer("Не удалось обработать аудио. Отправьте операцию текстом.")
            return
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
        if not text:
            await message.answer("Не удалось распознать аудио.")
            return
        await process_text(user.id, text, "voice", message)

    @dp.message(F.text)
    async def text_handler(message: Message) -> None:
        user = message.from_user
        if user is None or not message.text:
            return
        if message.text.startswith("/"):
            return
        if user.id in pending_period_input:
            try:
                start_date, end_date = parse_period_input(message.text)
            except ValueError as exc:
                await message.answer(str(exc))
                return
            pending_period_input.discard(user.id)
            totals = ctx.repo.get_category_totals(user.id, start_date=start_date, end_date=end_date)
            await message.answer(render_category_totals(totals, start_date=start_date, end_date=end_date))
            return
        await message.answer("Принял, обрабатываю...")
        await process_text(user.id, message.text, "text", message)

    return dp


async def run_bot() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    repo = SheetsRepository(settings.google_spreadsheet_id, settings.google_service_account_info())
    SheetsRepository.bootstrap_headers(repo)
    llm = OpenRouterClient(settings.openrouter_api_key, settings.openrouter_model)
    transcriber = GroqTranscriber(settings.groq_api_key)
    bot = Bot(token=settings.telegram_bot_token)
    dp = build_dispatcher(AppContext(settings, repo, llm, transcriber))
    await dp.start_polling(bot)
